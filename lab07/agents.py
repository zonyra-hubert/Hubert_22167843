"""Lab 7: the two worker agents (Venue and Catering) and the FIPA-ACL message format.

Every message between agents is a dict with FIPA-ACL fields:
    id, sender, receiver, performative, content, conversation_id, in_reply_to, timestamp
Performatives used:
    request          ask another agent to do something
    propose          offer a plan that meets the request
    refuse           decline because the request's conditions cannot be met (nothing was tried and broken)
    inform           report a fact or a final result
    accept-proposal  agree to a proposed plan
    failure          an attempted action broke (for example a data file could not be read)
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
TENT_COST = 1500  # from venues.json: an outdoor venue needs a tent if it may rain


def message(sender: str, receiver: str, performative: str, content: dict, conversation_id: str,
            in_reply_to: str | None = None) -> dict:
    return {"id": uuid.uuid4().hex[:8], "timestamp": datetime.now().isoformat(timespec="seconds"),
            "conversation_id": conversation_id,
            "sender": sender, "receiver": receiver, "performative": performative,
            "content": content, "in_reply_to": in_reply_to}


def load(name: str) -> list[dict]:
    data = json.loads((DATA / f"{name}.json").read_text())
    return data[name]


# ------------------------------------------------------------------ Venue Agent
def is_outdoor(venue: dict) -> bool:
    return any("outdoor" in c for c in venue["constraints"])


def venue_cost(venue: dict, rain_risk: bool) -> int:
    return venue["cost_ghs"] + (TENT_COST if rain_risk and is_outdoor(venue) else 0)


def shortlist_venues(event: dict) -> tuple[list[dict], dict]:
    """Venues that can hold the event and leave money for catering, cheapest first.
    Also returns why every other venue was rejected, for the refuse message."""
    keep, rejected = [], {}
    for v in load("venues"):
        cost = venue_cost(v, event["rain_risk"])
        if v["capacity"] < event["guests"]:
            rejected[v["name"]] = f"holds {v['capacity']}, need {event['guests']}"
        elif cost >= event["budget_ghs"]:
            rejected[v["name"]] = f"costs GHS {cost:,}, the whole budget is GHS {event['budget_ghs']:,}"
        elif any("in-house catering only" in c for c in v["constraints"]):
            rejected[v["name"]] = "in-house catering only: no price the Catering Agent can check"
        else:
            keep.append(v)
    keep.sort(key=lambda v: venue_cost(v, event["rain_risk"]))
    return keep, rejected


def handoff_context(event: dict, venue: dict) -> dict:
    """Everything the Catering Agent needs, so it never has to ask the Venue Agent or the user again."""
    cost = venue_cost(venue, event["rain_risk"])
    return {
        "event": event,
        "venue": {"id": venue["id"], "name": venue["name"], "cost_ghs": cost,
                  "has_kitchen": venue["has_kitchen"], "outdoor": is_outdoor(venue),
                  "open_flame_allowed": any("open-flame cooking allowed" in c for c in venue["constraints"]),
                  "external_caterers_with_kitchen": any("external caterers allowed" in c for c in venue["constraints"]),
                  "constraints": venue["constraints"]},
        "remaining_budget_ghs": event["budget_ghs"] - cost,
    }


# ------------------------------------------------------------------ Catering Agent
def caterer_fits_venue(caterer: dict, venue: dict) -> str | None:
    """None if the caterer can work at this venue, otherwise the reason it cannot."""
    for need in caterer["needs"]:
        if need.startswith("open-flame") and not venue["open_flame_allowed"]:
            return "needs open-flame cooking, not allowed at the venue"
        if need == "kitchen access" and not venue["external_caterers_with_kitchen"]:
            return "needs kitchen access, not offered to outside caterers"
        if need == "outdoor space" and not venue["outdoor"]:
            return "needs outdoor space"
    return None


def catering_options(ctx: dict) -> tuple[list[dict], dict]:
    """Every caterer/package that fits the venue, the guests, the diet and the remaining budget."""
    event, venue, budget = ctx["event"], ctx["venue"], ctx["remaining_budget_ghs"]
    options, rejected = [], {}
    for c in load("caterers"):
        reason = caterer_fits_venue(c, venue)
        if not reason and c["min_guests"] > event["guests"]:
            reason = f"minimum {c['min_guests']} guests"
        if not reason:
            missing = [d for d in event["dietary"] if not any(d in offer for offer in c["dietary"])]
            if missing:
                reason = f"cannot provide {', '.join(missing)}"
        if reason:
            rejected[c["name"]] = reason
            continue
        for package, per_head in (("standard", c["price_per_head_ghs"]),
                                  ("premium", c["price_per_head_ghs"] + c["premium_extra_per_head_ghs"])):
            total = per_head * event["guests"]
            if total <= budget:
                options.append({"caterer": c["name"], "package": package, "menu": c["packages"][package],
                                "per_head_ghs": per_head, "catering_cost_ghs": total})
            else:
                rejected[f"{c['name']} ({package})"] = f"GHS {total:,} is over the GHS {budget:,} left"
    return options, rejected


def best_option(options: list[dict]) -> dict:
    """The best food the budget allows: highest price per head, then the cheaper total."""
    return sorted(options, key=lambda o: (-o["per_head_ghs"], o["catering_cost_ghs"]))[0]
