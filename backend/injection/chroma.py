import chromadb
from pathlib import Path
BASE_DIR=Path(__file__).resolve().parent.parent
print(BASE_DIR)
DB_PATH=BASE_DIR/"chroma_db"
client=chromadb.PersistentClient(path=str(DB_PATH)) #To store the data in disk. So even after first run your data wont get vainsh
coll=client.get_or_create_collection(
    name="interview_experiences",
    metadata={"hnsw:space":"cosine"}
)
def store_chunk(chunks,embed):
    if len(chunks)!=len(embed):
        raise ValueError("Chunks and Embedding count doesnt match")
    if not chunks: return
    ids=[chunk["chunk_id"] for chunk in chunks]
    doc=[chunk["text"] for chunk in chunks]
    
    met = [
        {
            "source": chunk["source"],
            "page_number": chunk["page_number"],
            "year": chunk["year"],
            "company": chunk["company"],
            "role": chunk["role"]
        }
        for chunk in chunks
    ]

    coll.upsert(
        ids=ids,
        documents=doc,
        embeddings=embed,
        metadatas=met
    )
    """
    add() insert new rec and ignore duplicate while upsert() insert new rec or update existing id with new one
    so we use upsert() bcoz it may useful if we use an updated document
    """
    print(f"Stored {len(chunks)} chunks")
def get_count():
    return coll.count()