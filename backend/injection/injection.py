"""Explicit PDF ingestion. Preview changes before passing --apply."""
import argparse
from pathlib import Path

from backend.config import ROOT
from backend.injection.chroma import collection, store_chunk
from backend.injection.chunk import create_chunk
from backend.injection.embed import generate_embed
from backend.injection.parser import create_text

DOC_DIR = ROOT / "Interview Expreiences"
BATCH_SIZE = 32


def extract_meta(path, root=DOC_DIR):
    relative = path.relative_to(root)
    if len(relative.parts) not in (3, 4):
        raise ValueError("Expected year/company/[role/]file.pdf")
    year, company, *rest = relative.parts
    if not (len(year) == 4 and year.isdecimal()):
        raise ValueError("Expected a four-digit year folder")
    return {
        "year": year,
        "company": company,
        "role": rest[0] if len(rest) == 2 else "Not specified",
        "source": relative.as_posix(),
    }


def ingest_document(root=DOC_DIR, *, apply=False):
    target = collection()
    known = target.get(include=["documents", "metadatas"])
    ids = set(known["ids"])
    existing = {
        (meta.get("source", "").replace(chr(92), "/"), meta.get("page_number"), document)
        for meta, document in zip(known["metadatas"], known["documents"])
        if meta
    }
    if not root.is_dir():
        raise ValueError("PDF root does not exist")
    pending = stored = failures = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() != ".pdf":
            continue
        try:
            metadata = extract_meta(path, root)
            chunks = create_chunk(create_text(path), source=metadata["source"])
            unique = []
            for chunk in chunks:
                key = (chunk["source"], chunk["page_number"], chunk["text"])
                if chunk["chunk_id"] in ids or key in existing:
                    continue
                unique.append(chunk | metadata)
                ids.add(chunk["chunk_id"])
                existing.add(key)
            pending += len(unique)
            if apply:
                for start in range(0, len(unique), BATCH_SIZE):
                    batch = unique[start:start + BATCH_SIZE]
                    store_chunk(batch, generate_embed(batch), target)
                    stored += len(batch)
        except Exception as error:
            failures += 1
            print(f"Could not process {path.relative_to(root)} ({type(error).__name__})")
    print(f"New chunks found: {pending}. Stored: {stored}. Failed PDFs: {failures}.")
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DOC_DIR)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    raise SystemExit(bool(ingest_document(args.root, apply=args.apply)))
