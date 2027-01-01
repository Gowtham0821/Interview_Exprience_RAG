from functools import lru_cache

from backend.config import COLLECTION, DB_PATH

import chromadb
from chromadb.config import Settings


@lru_cache(maxsize=1)
def collection():
    if not (DB_PATH / "chroma.sqlite3").is_file():
        raise RuntimeError("The existing Chroma database is missing.")
    client = chromadb.PersistentClient(
        path=str(DB_PATH), settings=Settings(anonymized_telemetry=False)
    )
    return client.get_collection(COLLECTION)


def store_chunk(chunks, embeddings, target=None):
    if len(chunks) != len(embeddings):
        raise ValueError("Chunk and embedding counts differ.")
    if not chunks:
        return
    target = collection() if target is None else target
    target.add(
        ids=[chunk["chunk_id"] for chunk in chunks],
        documents=[chunk["text"] for chunk in chunks],
        embeddings=embeddings,
        metadatas=[
            {
                "source": chunk["source"],
                "page_number": chunk["page_number"],
                "year": str(chunk["year"]),
                "company": chunk["company"],
                "role": chunk["role"],
            }
            for chunk in chunks
        ],
    )
