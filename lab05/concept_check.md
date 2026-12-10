# Lab 5: Beliefs and Memory: Retrieval (RAG): Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Name the three sources of an LLM agent's beliefs and say which one can be wrong without anyone noticing.

_Your answer:_

1. **The model's training data** (parametric knowledge): what it learned before it was released.
2. **Retrieved documents** (long-term knowledge outside the model): the chunks pulled from the vector store for this question.
3. **Memory and state**: short-term (the current conversation) and long-term (facts saved between sessions, such as my `memory.json`).

The **training data** can be wrong without anyone noticing. It has no source and no date. It may be out of date or about a different clinic, and the model states it just as confidently as a real fact. A retrieved chunk can be checked: my agent cites `[1]` with the file and section. That's why my answer prompt forbids outside knowledge for clinic facts.

## Q2. Why do we use overlap when splitting text into chunks?

_Your answer:_

A chunk boundary can fall in the middle of a sentence or list, so a fact ends up split across two chunks and neither one contains it whole. With overlap, each chunk repeats the last few words of the one before, so a fact near a boundary appears complete in at least one chunk and can still be retrieved. The cost is a few more chunks and some duplicated text. My `ingest.py --compare` measures this: fixed 40-word chunks with no overlap against 10 words of overlap (see `evidence/chunking.md`).

## Q3. The agent answers "The lab opens at 7am on Saturday" but no document says so. What is this failure called, and name two ways to reduce it.

_Your answer:_

It is a **hallucination**: an ungrounded answer that sounds confident but is not supported by the retrieved context. It is especially easy here, because the lab *does* open at 7:00am on weekdays, so the model mixes two facts. On Saturday it opens at 8:00am.

Ways to reduce it (my agent uses all three):
- **Ground the answer:** tell the model to answer only from the numbered passages and to cite them, so every claim can be checked against `[n]`.
- **Allow "I don't know":** give an exact fallback reply when the passages do not contain the answer. If no chunk is close enough (cosine distance above the limit), skip the model completely.
- **Retrieve better:** use chunks that keep their heading ("Opening Hours > Laboratory: Saturday 8:00am…") so the Saturday line is not separated from the word "laboratory".

## Q4. Why must "What about Sunday?" be rewritten before retrieval?

_Your answer:_

Retrieval looks only at the text of the query, not the conversation. "What about Sunday?" has no subject: it could match the OPD, the pharmacy or the laboratory Sunday lines equally, or none of them. The agent's short-term memory knows the previous question was about the **laboratory**, so a rewrite step turns it into "What are the laboratory opening hours on Sunday?" before searching. Then the right chunk is found. My `rewrite()` does this with the last three turns of the conversation.
