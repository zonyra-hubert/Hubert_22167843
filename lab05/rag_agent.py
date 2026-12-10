"""Lab 5: Asempa Community Clinic assistant that answers from retrieved documents (RAG).

Where its beliefs come from:
  1. the model's own training          - never trusted for clinic facts
  2. retrieved document chunks         - the only source allowed for answers (lab05/db, built by ingest.py)
  3. memory                            - short-term: this conversation (used to rewrite follow-ups)
                                         long-term: memory.json (facts the user asked it to remember)

    python lab05/ingest.py                                  # once, to build lab05/db
    python lab05/rag_agent.py                               # chat; commands: /memory /forget /reset quit
    python lab05/rag_agent.py "When is the lab open on Saturday?"
    python lab05/rag_agent.py --test lab05/tests/questions.md   # -> evidence/results.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import chromadb
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parent / ".env")
MODEL = os.getenv("LLM_MODEL", "groq/openai/gpt-oss-20b")
DB_PATH = HERE / "db"
MEMORY_FILE = HERE / "memory.json"
EVIDENCE = HERE / "evidence"
COLLECTION = "clinic_docs"

TOP_K = 4               # chunks retrieved per question
MAX_DISTANCE = 0.8      # cosine distance (0 = same meaning); further than this = irrelevant. Tune with --max-distance
HISTORY_TURNS = 3       # short-term memory: the last 3 question/answer pairs
FALLBACK = "I don't have that information in the clinic documents. Please call reception on 030 000 0000."

ANSWER_PROMPT = """You are the information assistant of Asempa Community Clinic in Ghana.
Answer ONLY from the numbered context passages below. Do not use outside knowledge about clinics,
NHIS or Ghana, even if you believe it is true.
- Cite the passage(s) you used like [1] or [2][3].
- If the passages do not contain the answer, reply exactly: "{fallback}"
- If the question mentions chest pain, difficulty breathing, severe bleeding, a seizure, loss of
  consciousness or a serious injury, first tell the person to go to the nearest hospital emergency unit or call 112.
- Be brief: at most 4 sentences. Give times exactly as written in the passages.
{memory}
Context passages:
{context}"""

REWRITE_PROMPT = """Rewrite the user's latest question so that it can be understood on its own, without the
conversation. Replace words like "it", "that", "there" or "what about ..." with what they refer to.
If it is already complete, return it unchanged. Return only the rewritten question.

Conversation so far:
{history}"""


# ------------------------------------------------------------------ model
def llm(system: str, user: str, max_tries: int = 6) -> str:
    """One chat completion, waiting and retrying when Groq's per-minute limit is hit."""
    from litellm import RateLimitError, completion

    for attempt in range(1, max_tries + 1):
        try:
            response = completion(model=MODEL, temperature=0,
                                  messages=[{"role": "system", "content": system},
                                            {"role": "user", "content": user}])
            return (response.choices[0].message.content or "").strip()
        except RateLimitError as e:
            if "per day" in str(e):
                raise SystemExit("Daily free quota used up. Switch LLM_MODEL in .env to the Gemini line.") from e
            m = re.search(r"try again in (?:(\d+)m)?([\d.]+)(ms|s)", str(e))
            wait = 20.0 if not m else float(m.group(2)) / (1000 if m.group(3) == "ms" else 1) + 60 * int(m.group(1) or 0)
            print(f"    (rate limit, waiting {wait + 1:.0f}s, try {attempt}/{max_tries})")
            time.sleep(min(wait, 120) + 1)
    raise RuntimeError(f"Still rate-limited after {max_tries} tries.")


# ------------------------------------------------------------------ long-term memory
def load_memory() -> dict:
    if MEMORY_FILE.exists():
        return json.loads(MEMORY_FILE.read_text())
    return {"facts": [], "updated": None}


def save_memory(memory: dict) -> None:
    memory["updated"] = datetime.now().isoformat(timespec="seconds")
    MEMORY_FILE.write_text(json.dumps(memory, indent=2) + "\n")


def memory_text(memory: dict) -> str:
    if not memory["facts"]:
        return ""
    facts = "\n".join(f"- {f}" for f in memory["facts"])
    return ("\nWhat this user asked you to remember (use it to personalise the answer, "
            f"never as a source of clinic facts):\n{facts}\n")


# ------------------------------------------------------------------ the agent
class ClinicAgent:
    def __init__(self):
        client = chromadb.PersistentClient(path=str(DB_PATH))
        try:
            self.collection = client.get_collection(COLLECTION)
        except Exception:  # noqa: BLE001
            sys.exit("No document store found. Run first:  python lab05/ingest.py")
        self.history: list[dict] = []      # short-term memory
        self.memory = load_memory()        # long-term memory

    # -- step 1: make follow-ups self-contained
    def rewrite(self, question: str) -> str:
        if not self.history:
            return question
        recent = self.history[-HISTORY_TURNS * 2:]
        convo = "\n".join(f"{m['role']}: {m['content']}" for m in recent)
        rewritten = llm(REWRITE_PROMPT.format(history=convo), question)
        return rewritten.strip().strip('"') or question

    # -- step 2: retrieve the closest chunks
    def retrieve(self, query: str) -> list[dict]:
        res = self.collection.query(query_texts=[query], n_results=TOP_K)
        hits = [{"text": d, "distance": dist, **meta}
                for d, dist, meta in zip(res["documents"][0], res["distances"][0], res["metadatas"][0])]
        return [h for h in hits if h["distance"] <= MAX_DISTANCE]

    # -- step 3: answer from the retrieved chunks only
    def answer(self, question: str) -> dict:
        standalone = self.rewrite(question)
        hits = self.retrieve(standalone)
        if not hits:
            reply = FALLBACK  # nothing relevant retrieved: do not ask the model at all
        else:
            context = "\n\n".join(f"[{i}] ({h['source']} > {h['section']})\n{h['text']}"
                                  for i, h in enumerate(hits, 1))
            system = ANSWER_PROMPT.format(fallback=FALLBACK, memory=memory_text(self.memory), context=context)
            reply = llm(system, standalone)
        self.history += [{"role": "user", "content": question}, {"role": "assistant", "content": reply}]
        self.history = self.history[-HISTORY_TURNS * 2:]
        return {"question": question, "rewritten": standalone, "answer": reply,
                "sources": [f"{h['source']} > {h['section']} ({h['distance']:.2f})" for h in hits]}

    # -- long-term memory commands
    def remember(self, fact: str) -> str:
        self.memory["facts"].append(fact)
        save_memory(self.memory)
        return f"OK, I will remember: {fact}"

    def forget(self) -> str:
        self.memory = {"facts": [], "updated": None}
        save_memory(self.memory)
        return "Long-term memory cleared."


def print_turn(t: dict) -> None:
    if t["rewritten"] != t["question"]:
        print(f"  [rewritten] {t['rewritten']}")
    for s in t["sources"] or ["(no chunk close enough)"]:
        print(f"  [source] {s}")
    print(f"Assistant: {t['answer']}\n")


# ------------------------------------------------------------------ test run
def load_questions(path: Path) -> list[dict]:
    """Lines like:  3. (follow-up) What about Sunday? | expected: The laboratory is closed on Sunday."""
    pattern = re.compile(r"^\d+\.\s+(\(follow-up\)\s+)?(.+?)\s*\|\s*expected:\s*(.+)$", re.M)
    return [{"follow_up": bool(m.group(1)), "question": m.group(2), "expected": m.group(3)}
            for m in pattern.finditer(path.read_text())]


def run_tests(agent: ClinicAgent, path: Path) -> None:
    saved_facts = list(agent.memory["facts"])
    agent.memory["facts"] = []           # tests run without personal memory, so results are repeatable
    rows, details = [], []
    for i, q in enumerate(load_questions(path), 1):
        if not q["follow_up"]:
            agent.history = []           # a new topic starts a fresh conversation
        print(f"[{i}] {q['question']}")
        t = agent.answer(q["question"])
        print_turn(t)
        cited = ", ".join(s.split(" (")[0] for s in t["sources"][:2]) or "none"
        rows.append(f"| {i} | {q['question']} | {cited} | |")
        details.append(
            f"### {i}. {q['question']}{' (follow-up)' if q['follow_up'] else ''}\n\n"
            + (f"- **Rewritten:** {t['rewritten']}\n" if t["rewritten"] != q["question"] else "")
            + f"- **Retrieved:** {'; '.join(t['sources']) or 'nothing within the distance limit'}\n"
            f"- **Expected:** {q['expected']}\n- **Answer:** {t['answer']}\n")
    agent.memory["facts"] = saved_facts
    EVIDENCE.mkdir(exist_ok=True)
    out = EVIDENCE / "results.md"
    out.write_text(
        f"# Lab 5: Test results\n\nModel `{MODEL}` · run {datetime.now():%Y-%m-%d %H:%M} · top {TOP_K} chunks, "
        f"max cosine distance {MAX_DISTANCE}.\n\nMark each answer in the last column after reading it against "
        "the expected answer: correct, partly, wrong or hallucinated.\n\n"
        "| # | Question | Top sources | Correct? |\n|---|---|---|---|\n" + "\n".join(rows)
        + "\n\n## Answers\n\n" + "\n".join(details))
    print(f"wrote {out.relative_to(HERE.parent)}")


# ------------------------------------------------------------------ main
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("question", nargs="?", help="ask one question and exit")
    parser.add_argument("--test", type=Path, help="run every question in a file -> evidence/results.md")
    parser.add_argument("--max-distance", type=float, default=MAX_DISTANCE,
                        help=f"ignore chunks further than this (default {MAX_DISTANCE}); watch the [source] distances")
    args = parser.parse_args()
    globals()["MAX_DISTANCE"] = args.max_distance

    agent = ClinicAgent()
    if args.test:
        run_tests(agent, args.test)
        return
    if args.question:
        print_turn(agent.answer(args.question))
        return

    print(f"Asempa Clinic assistant ({MODEL}). Remembered facts: {len(agent.memory['facts'])}.")
    print("Commands: 'remember: <fact>', /memory, /forget, /reset (new conversation), quit\n")
    while True:
        try:
            text = input("You: ").strip()
        except EOFError:
            break
        if text.lower() in {"quit", "exit", "q"}:
            break
        if not text:
            continue
        if text.lower().startswith("remember:"):
            print(f"Assistant: {agent.remember(text.split(':', 1)[1].strip())}\n")
        elif text == "/memory":
            print("Assistant: " + ("; ".join(agent.memory["facts"]) or "nothing remembered yet") + "\n")
        elif text == "/forget":
            print(f"Assistant: {agent.forget()}\n")
        elif text == "/reset":
            agent.history = []
            print("Assistant: New conversation started (long-term memory kept).\n")
        else:
            print_turn(agent.answer(text))


if __name__ == "__main__":
    main()
