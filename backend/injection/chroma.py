
import chromadb
from pathlib import Path



BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "chroma_db"

print("Database path:", DB_PATH)

client = chromadb.PersistentClient(path=str(DB_PATH))

coll = client.get_or_create_collection(
    name="interview_experiences",
    metadata={"hnsw:space": "cosine"}
)


def store_chunk(chunks, embed):

    if len(chunks) != len(embed):
        raise ValueError("Chunks and embeddings count doesn't match.")

    if not chunks:
        return

    ids = [chunk["chunk_id"] for chunk in chunks]
    documents = [chunk["text"] for chunk in chunks]

    metadatas = [
        {
            "source": chunk["source"],
            "page_number": chunk["page_number"],
            "year": str(chunk["year"]),
            "company": chunk["company"],
            "role": chunk["role"]
        }
        for chunk in chunks
    ]

    coll.upsert(
        ids=ids,
        documents=documents,
        embeddings=embed,
        metadatas=metadatas
    )

    print(f"Stored {len(chunks)} chunks.")


def get_count():
    return coll.count()


if __name__ == "__main__":
    print("Collection:", coll.name)
    print("Total chunks:", get_count())
