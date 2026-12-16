"""Lab 7: event-planning multi-agent system in LangGraph (fictional data).

Agents (nodes):
  orchestrator    receives the user's event request, delegates to the Venue Agent, reports back to the user
  venue_agent     shortlists venues, then HANDS OFF to the Catering Agent with the full context
  catering_agent  finds a caterer and package for that venue; proposes the full plan to the orchestrator,
                  or refuses back to the Venue Agent, which re-plans with its next venue

    python lab07/orchestrator.py                             # 80 guests, GHS 20,000 (the default scenario)
    python lab07/orchestrator.py --guests 80 --budget 20000 --dietary halal --rain
    python lab07/orchestrator.py --request "Dinner for 60 people, GHS 15,000, some vegetarians"   # parsed by the LLM
    python lab07/orchestrator.py --all                       # five scenarios -> evidence/messages.jsonl
    python lab07/orchestrator.py --mermaid                   # the graph -> evidence/graph.md
"""
from __future__ import annotations

import argparse
import json
import operator
import os
import re
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph

from agents import (best_option, catering_options, handoff_context, message, shortlist_venues)

HERE = Path(__file__).resolve().parent
LOG = HERE / "evidence" / "messages.jsonl"
load_dotenv(HERE.parent / ".env")
MODEL = os.getenv("LLM_MODEL", "groq/openai/gpt-oss-20b")


class PlanState(TypedDict, total=False):
    conversation_id: str
    event: dict
    messages: Annotated[list[dict], operator.add]   # every agent appends; nothing is overwritten
    candidates: list[dict]                         # the Venue Agent's remaining venues (its own plan)
    rejected_venues: dict
    plan: dict
    use_llm: bool


def last(state: PlanState) -> dict:
    return state["messages"][-1]


# ------------------------------------------------------------------ orchestrator
def orchestrator(state: PlanState) -> dict:
    cid, msgs = state["conversation_id"], state.get("messages", [])
    if not msgs:  # a new job: delegate to the Venue Agent
        return {"messages": [message("user", "orchestrator", "request", state["event"], cid),
                             message("orchestrator", "venue_agent", "request",
                                     {"task": "find a venue and catering within budget", **state["event"]}, cid)]}
    incoming = last(state)
    if incoming["performative"] == "propose":
        plan = incoming["content"]
        reply = summarise(plan, state) if state.get("use_llm") else plain_summary(plan)
        return {"plan": plan, "messages": [
            message("orchestrator", "catering_agent", "accept-proposal", {"plan_id": plan["plan_id"]}, cid,
                    in_reply_to=incoming["id"]),
            message("orchestrator", "user", "inform", {"answer": reply, "plan": plan}, cid)]}
    # the Venue Agent refused: explain why and what would make it possible
    reasons = incoming["content"]
    lines = "\n".join(f"  - {venue}: {why}" for venue, why in reasons["rejected"].items())
    reply = ("No venue and caterer combination fits this request:\n" + lines +
             "\nTry a larger budget, fewer guests or fewer dietary requirements.")
    return {"messages": [message("orchestrator", "user", "inform", {"answer": reply, "reasons": reasons}, cid)]}


def plain_summary(p: dict) -> str:
    return (f"Book {p['venue']} (GHS {p['venue_cost_ghs']:,}) with {p['caterer']} {p['package']} catering "
            f"at GHS {p['per_head_ghs']} per head (GHS {p['catering_cost_ghs']:,}). Total GHS {p['total_ghs']:,}, "
            f"GHS {p['left_over_ghs']:,} under budget. Venue rules: {'; '.join(p['venue_constraints'])}.")


# ------------------------------------------------------------------ Venue Agent
def venue_agent(state: PlanState) -> dict:
    cid, incoming = state["conversation_id"], last(state)
    if incoming["sender"] == "orchestrator":           # new request: make a plan (an ordered shortlist)
        candidates, rejected = shortlist_venues(state["event"])
    else:                                              # the Catering Agent refused: drop that venue, re-plan
        candidates, rejected = state["candidates"][1:], dict(state.get("rejected_venues", {}))
        rejected[incoming["content"]["venue"]] = "no caterer fits the venue, diet and remaining budget"
    if not candidates:
        summary = "; ".join(f"{k}: {v}" for k, v in rejected.items())
        return {"candidates": [], "rejected_venues": rejected, "messages": [
            message("venue_agent", "orchestrator", "refuse", {"summary": summary, "rejected": rejected}, cid,
                    in_reply_to=incoming["id"])]}
    ctx = handoff_context(state["event"], candidates[0])
    return {"candidates": candidates, "rejected_venues": rejected, "messages": [
        message("venue_agent", "catering_agent", "request", {"task": "cater at this venue", **ctx}, cid,
                in_reply_to=incoming["id"])]}


# ------------------------------------------------------------------ Catering Agent
def catering_agent(state: PlanState) -> dict:
    cid, incoming = state["conversation_id"], last(state)
    ctx = incoming["content"]
    options, rejected = catering_options(ctx)
    if not options:
        summary = "; ".join(f"{k}: {v}" for k, v in rejected.items())
        return {"messages": [message("catering_agent", "venue_agent", "refuse",
                                     {"venue": ctx["venue"]["name"], "summary": summary}, cid,
                                     in_reply_to=incoming["id"])]}
    o, v = best_option(options), ctx["venue"]
    total = v["cost_ghs"] + o["catering_cost_ghs"]
    plan = {"plan_id": f"{cid}-{v['id']}", "venue": v["name"], "venue_cost_ghs": v["cost_ghs"],
            "venue_constraints": v["constraints"], **o, "total_ghs": total,
            "left_over_ghs": ctx["event"]["budget_ghs"] - total}
    # handoff complete: the Catering Agent answers the orchestrator directly
    return {"messages": [message("catering_agent", "orchestrator", "propose", plan, cid,
                                 in_reply_to=incoming["id"])]}


# ------------------------------------------------------------------ routing and graph
def route(state: PlanState) -> str:
    """Deliver the last message to the agent it is addressed to; a message to the user ends the run."""
    receiver = last(state)["receiver"]
    return END if receiver == "user" else receiver


def build_graph():
    g = StateGraph(PlanState)
    g.add_node("orchestrator", orchestrator)
    g.add_node("venue_agent", venue_agent)
    g.add_node("catering_agent", catering_agent)
    g.add_edge(START, "orchestrator")
    targets = {"orchestrator": "orchestrator", "venue_agent": "venue_agent",
               "catering_agent": "catering_agent", END: END}
    for node in ("orchestrator", "venue_agent", "catering_agent"):
        g.add_conditional_edges(node, route, targets)
    return g.compile()


# ------------------------------------------------------------------ optional LLM steps
def llm(system: str, user: str) -> str:
    from litellm import completion
    r = completion(model=MODEL, temperature=0,
                   messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
    return (r.choices[0].message.content or "").strip()


def parse_request(text: str) -> dict:
    """Turn a free-text request into the event fields the agents need."""
    reply = llm('Extract the event details. Reply with JSON only: {"guests": int, "budget_ghs": int, '
                '"dietary": ["vegetarian"|"halal"], "rain_risk": true|false}. Use [] and false when not mentioned.',
                text)
    data = json.loads(re.search(r"\{.*\}", reply, re.S).group(0))
    return {"guests": int(data["guests"]), "budget_ghs": int(data["budget_ghs"]),
            "dietary": [d.lower() for d in data.get("dietary", [])], "rain_risk": bool(data.get("rain_risk"))}


def summarise(plan: dict, state: PlanState) -> str:
    return llm("Write a short, friendly confirmation (3 sentences) of this event plan for the organiser. "
               "Use only the facts given; amounts in GHS.", json.dumps(plan))


# ------------------------------------------------------------------ running
SCENARIOS = {
    "default":     {"guests": 80, "budget_ghs": 20000, "dietary": [], "rain_risk": False},
    "halal":       {"guests": 80, "budget_ghs": 20000, "dietary": ["halal"], "rain_risk": False},
    "halal-rain":  {"guests": 80, "budget_ghs": 20000, "dietary": ["halal"], "rain_risk": True},
    "tiny-budget": {"guests": 80, "budget_ghs": 1200, "dietary": [], "rain_risk": False},
    "too-many":    {"guests": 250, "budget_ghs": 60000, "dietary": [], "rain_risk": False},
}


def run(app, event: dict, cid: str, use_llm: bool) -> dict:
    final = app.invoke({"conversation_id": cid, "event": event, "messages": [], "use_llm": use_llm})
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a") as f:
        for m in final["messages"]:
            f.write(json.dumps(m) + "\n")
    print(f"\n=== {cid}: {event}")
    for m in final["messages"]:
        print(f"  {m['sender']:>14} -> {m['receiver']:<14} {m['performative']:<16} "
              f"{json.dumps(m['content'])[:90]}")
    print("  ANSWER:", final["messages"][-1]["content"]["answer"])
    return final


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--guests", type=int, default=80)
    ap.add_argument("--budget", type=int, default=20000)
    ap.add_argument("--dietary", nargs="*", default=[], help="e.g. halal vegetarian")
    ap.add_argument("--rain", action="store_true", help="rain is possible (outdoor venues need a tent)")
    ap.add_argument("--request", help="free-text request, parsed by the LLM")
    ap.add_argument("--llm", action="store_true", help="let the LLM write the final confirmation")
    ap.add_argument("--all", action="store_true", help="run the five test scenarios into a fresh log")
    ap.add_argument("--mermaid", action="store_true", help="save the graph as Mermaid")
    args = ap.parse_args()

    app = build_graph()
    if args.mermaid:
        (HERE / "evidence").mkdir(exist_ok=True)
        (HERE / "evidence" / "graph.md").write_text("```mermaid\n" + app.get_graph().draw_mermaid() + "```\n")
        print(app.get_graph().draw_mermaid())
        return
    if args.all:
        LOG.unlink(missing_ok=True)
        for i, (name, event) in enumerate(SCENARIOS.items(), 1):
            run(app, event, f"evt-{i:03d}-{name}", args.llm)
        print(f"\nwrote {LOG.relative_to(HERE.parent)}")
        return
    event = parse_request(args.request) if args.request else {
        "guests": args.guests, "budget_ghs": args.budget, "dietary": [d.lower() for d in args.dietary],
        "rain_risk": args.rain}
    run(app, event, "evt-custom", args.llm or bool(args.request))


if __name__ == "__main__":
    main()
