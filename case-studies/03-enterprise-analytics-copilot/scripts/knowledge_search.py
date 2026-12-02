
"""Build and search the Enterprise Analytics Copilot knowledge index."""

import argparse
from pathlib import Path

import chromadb

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"
INDEX = ROOT / "artifacts" / "chroma"
COLLECTION = "olist_knowledge"


def chunks_from_document(path):
    """Split Markdown by section, then into overlapping word chunks."""
    title = path.stem
    section = "Overview"
    lines = []

    def emit():
        words = " ".join(lines).split()
        for start in range(0, len(words), 100):
            piece = words[start:start + 120]
            if piece:
                yield {
                    "source": path.name,
                    "section": section,
                    "text": f"{title} — {section}\n" + " ".join(piece),
                }

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            yield from emit()
            section = line[3:].strip()
            lines = []
        else:
            lines.append(line)

    yield from emit()


def build_index():
    """Rebuild the index from the current Markdown files."""
    documents = sorted(KNOWLEDGE.glob("*.md"))
    if not documents:
        raise FileNotFoundError("No knowledge documents found")

    client = chromadb.PersistentClient(path=str(INDEX))

    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)

    collection = client.create_collection(COLLECTION)

    ids = []
    texts = []
    metadata = []

    for path in documents:
        for index, chunk in enumerate(chunks_from_document(path)):
            ids.append(f"{path.stem}-{index}")
            texts.append(chunk["text"])
            metadata.append({
                "source": chunk["source"],
                "section": chunk["section"],
            })

    collection.add(
        ids=ids,
        documents=texts,
        metadatas=metadata,
    )

    print(f"Indexed {len(texts)} chunks from {len(documents)} documents.")


def get_collection():
    """Return a populated knowledge collection, building it when absent."""
    client = chromadb.PersistentClient(path=str(INDEX))
    collection_names = {collection.name for collection in client.list_collections()}

    if COLLECTION not in collection_names:
        build_index()
        client = chromadb.PersistentClient(path=str(INDEX))

    collection = client.get_collection(COLLECTION)
    if collection.count() == 0:
        build_index()
        client = chromadb.PersistentClient(path=str(INDEX))
        collection = client.get_collection(COLLECTION)

    return collection


def search(question):
    """Retrieve supporting evidence for a stakeholder question."""
    collection = get_collection()

    results = collection.query(
        query_texts=[question],
        n_results=min(3, collection.count()),
    )

    for number, (text, meta) in enumerate(
        zip(results["documents"][0], results["metadatas"][0]),
        start=1,
    ):
        print(f"\n[{number}] {meta['source']}")
        print(f"Section: {meta['section']}")
        print(f"Evidence: {text[:700]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--question")
    args = parser.parse_args()

    if args.build:
        build_index()
    elif args.question:
        search(args.question)
    else:
        parser.error("Use --build or --question")
