"""Lab 5: split the clinic documents into chunks and store them in ChromaDB.

    python lab05/ingest.py                         # build lab05/db with the default settings
    python lab05/ingest.py --strategy fixed --size 60 --overlap 15
    python lab05/ingest.py --compare               # try several settings -> evidence/chunking.md

Chroma's default embedding model (all-MiniLM-L6-v2) turns each chunk into a vector.
It is downloaded once on the first run (about 80 MB) and runs locally, with no API key.
"""
from __future__ import annotations

import argparse
import re
from datetime import datetime
from pathlib import Path

import chromadb

HERE = Path(__file__).resolve().parent
DOCS = HERE / "docs"
DB_PATH = HERE / "db"
EVIDENCE = HERE / "evidence"
COLLECTION = "clinic_docs"

DEFAULT_STRATEGY, DEFAULT_SIZE, DEFAULT_OVERLAP = "heading", 120, 20


# ------------------------------------------------------------------ chunking
def word_windows(words: list[str], size: int, overlap: int) -> list[list[str]]:
    """Cut a list of words into windows of `size` words. Each window repeats the last
    `overlap` words of the one before, so a sentence cut at a boundary appears whole in one of them."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    step = size - overlap
    windows = []
    for start in range(0, len(words), step):
        windows.append(words[start:start + size])
        if start + size >= len(words):
            break
    return windows


def split_sections(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Return the document title and its (heading, body) sections, split on '## ' headings."""
    title = re.search(r"^# (.+)$", text, re.M).group(1).strip()
    parts = re.split(r"^## (.+)$", text, flags=re.M)  # [intro, heading1, body1, heading2, body2, ...]
    sections = [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts), 2)]
    return title, sections


def chunk_document(path: Path, strategy: str, size: int, overlap: int) -> list[dict]:
    text = path.read_text()
    title, sections = split_sections(text)
    chunks = []
    if strategy == "fixed":
        # Ignore the structure: one long run of words, cut every `size` words.
        words = re.sub(r"^#+ ", "", text, flags=re.M).split()
        for i, window in enumerate(word_windows(words, size, overlap)):
            chunks.append({"text": " ".join(window), "section": f"words {i * (size - overlap) + 1}+"})
    elif strategy == "heading":
        # One chunk per section, starting with the document title and heading, so a chunk such as
        # "Saturday: 8:00am to 12:00 noon" still says it is about the LABORATORY's opening hours.
        for heading, body in sections:
            header = f"{title} > {heading}:"
            for window in word_windows(body.split(), size, overlap):
                chunks.append({"text": f"{header} {' '.join(window)}", "section": heading})
    else:
        raise ValueError(f"unknown strategy {strategy!r}")
    for i, c in enumerate(chunks):
        c.update(source=path.name, id=f"{path.stem}-{i:02d}")
    return chunks


def all_chunks(strategy: str, size: int, overlap: int) -> list[dict]:
    return [c for path in sorted(DOCS.glob("*.md")) for c in chunk_document(path, strategy, size, overlap)]


# ------------------------------------------------------------------ storing
def build_collection(client, chunks: list[dict], name: str = COLLECTION):
    """Start from an empty collection each time, so re-running ingest never duplicates chunks."""
    try:
        client.delete_collection(name)
    except Exception:  # noqa: BLE001 - it did not exist yet
        pass
    collection = client.create_collection(name, metadata={"hnsw:space": "cosine"})
    collection.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[{"source": c["source"], "section": c["section"]} for c in chunks],
    )
    return collection


# ------------------------------------------------------------------ chunking experiment
# Each probe question has a phrase that only the correct passage contains.
PROBES = [
    ("What are the laboratory hours on Saturday?", "8:00am to 12:00 noon"),
    ("When is the pharmacy open on Sunday?", "10:00am to 2:00pm"),
    ("What time must I come for a fasting blood sugar test?", "7:00am and 10:00am"),
    ("Can I pay with a Visa card?", "Card payments are not accepted"),
    ("How long before lipid profile results are ready?", "next working day"),
    ("When can I visit a patient under observation?", "4:00pm and 5:00pm"),
]
SETTINGS = [("fixed", 40, 0), ("fixed", 40, 10), ("fixed", 120, 20), ("heading", 120, 20)]


def compare(k: int = 3) -> None:
    client = chromadb.EphemeralClient()  # in memory: experiments do not touch lab05/db
    rows, details = [], []
    for strategy, size, overlap in SETTINGS:
        chunks = all_chunks(strategy, size, overlap)
        coll = build_collection(client, chunks, name=f"exp_{strategy}_{size}_{overlap}")
        top1 = topk = 0
        lines = []
        for question, phrase in PROBES:
            res = coll.query(query_texts=[question], n_results=k)
            docs = res["documents"][0]
            hit1, hitk = phrase in docs[0], any(phrase in d for d in docs)
            top1 += hit1
            topk += hitk
            first = res["metadatas"][0][0]
            lines.append(f"| {question} | {'yes' if hit1 else 'no'} | {'yes' if hitk else 'no'} | "
                         f"{first['source']} > {first['section']} |")
        avg = sum(len(c["text"].split()) for c in chunks) / len(chunks)
        label = f"{strategy}, size {size}, overlap {overlap}"
        rows.append(f"| {label} | {len(chunks)} | {avg:.0f} | {top1}/{len(PROBES)} | {topk}/{len(PROBES)} |")
        details.append(f"### {label}\n\n| Question | Top 1 correct | In top {k} | Top result |\n"
                       f"|---|---|---|---|\n" + "\n".join(lines) + "\n")
        print(f"{label:32s} chunks={len(chunks):3d}  top1={top1}/{len(PROBES)}  top{k}={topk}/{len(PROBES)}")

    EVIDENCE.mkdir(exist_ok=True)
    out = EVIDENCE / "chunking.md"
    out.write_text(
        f"# Lab 5: Chunking experiment\n\nRun {datetime.now():%Y-%m-%d %H:%M} · embedding: Chroma default "
        f"(all-MiniLM-L6-v2) · cosine distance · top {k}.\n\nA retrieval counts as correct when the retrieved "
        "chunk contains the phrase that answers the probe question.\n\n"
        f"| Setting | Chunks | Avg words | Top 1 correct | In top {k} |\n|---|---|---|---|---|\n"
        + "\n".join(rows) + "\n\n" + "\n".join(details))
    print(f"wrote {out.relative_to(HERE.parent)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--strategy", choices=["heading", "fixed"], default=DEFAULT_STRATEGY)
    parser.add_argument("--size", type=int, default=DEFAULT_SIZE, help="chunk size in words")
    parser.add_argument("--overlap", type=int, default=DEFAULT_OVERLAP, help="words repeated between chunks")
    parser.add_argument("--compare", action="store_true", help="run the chunking experiment")
    args = parser.parse_args()

    if args.compare:
        compare()
        return
    chunks = all_chunks(args.strategy, args.size, args.overlap)
    build_collection(chromadb.PersistentClient(path=str(DB_PATH)), chunks)
    print(f"Stored {len(chunks)} chunks from {len(list(DOCS.glob('*.md')))} documents in "
          f"{DB_PATH.relative_to(HERE.parent)} ({args.strategy}, size {args.size}, overlap {args.overlap})")
    for c in chunks[:3]:
        print(f"  {c['id']}: {c['text'][:90]}...")


if __name__ == "__main__":
    main()
