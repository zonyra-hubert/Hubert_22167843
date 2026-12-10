# Lab 5 notes: beliefs and memory in my clinic agent

## Where each belief comes from

| Belief source | In my agent | Trusted for | Lifetime |
|---|---|---|---|
| Training data | the LLM itself | language only, never clinic facts | fixed |
| Retrieved documents | `lab05/db` (ChromaDB), built by `ingest.py` from `docs/` | every clinic fact, with a citation | until the next ingest |
| Short-term memory | `agent.history`, the last 3 question/answer pairs | rewriting follow-ups ("What about Sunday?") | one conversation (`/reset` clears it) |
| Long-term memory | `memory.json`, facts the user asks to keep (`remember: ...`) | personalising answers, never clinic facts | across sessions (`/forget` clears it) |

## Pipeline for one question

1. **Rewrite**: if there is conversation history, the model turns the question into a stand-alone one.
2. **Retrieve**: the 4 closest chunks by cosine distance. Chunks further than `MAX_DISTANCE` (0.8) are dropped.
3. **Answer**: if nothing is left, reply with the fixed fallback without calling the model. Otherwise the model answers only from the numbered passages and cites them.
4. **Remember**: the question and answer are added to short-term memory.

## Design choices

- **Chunking:** by `##` heading, with the document title and heading at the start of every chunk ("Opening Hours > Laboratory: …"). The clinic documents are short sections, each about one topic, so a section is a natural unit. The prefix stops lines like "Saturday: 8:00am to 12:00 noon" from losing what they are about.
- **Overlap:** 20 words, used only when a section is longer than 120 words.
- **Distance limit:** 0.8 is a starting point. Tune it with `--max-distance` from the distances printed after each `[source]` line. Too low and good questions get "I don't have that information"; too high and unrelated chunks reach the model.
- **Emergencies:** the answer prompt always puts the hospital emergency unit / 112 first.

## Observations from my runs

- _Which chunking setting won in `evidence/chunking.md`, and why:_
- _A question the agent got wrong or only partly right, and the cause (retrieval or generation):_
- _How "What about Sunday?" was rewritten:_
- _Did a remembered fact change an answer?_
