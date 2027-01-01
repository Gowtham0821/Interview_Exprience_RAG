from backend.config import EMBED_DIMENSION, EMBED_MODEL
from backend.local import client


def _embed(text):
    embeddings = client.embed(model=EMBED_MODEL, input=text, keep_alive=0)["embeddings"]
    if len(embeddings) != len(text) or any(len(vector) != EMBED_DIMENSION for vector in embeddings):
        raise ValueError(f"Expected {EMBED_DIMENSION}-dimensional Qwen embeddings.")
    return embeddings


def generate_embed(chunks):
    return _embed([chunk["text"] for chunk in chunks]) if chunks else []


def generate_query_embed(query):
    return _embed([query])[0]


def generate_query_embeddings(queries):
    return _embed(queries) if queries else []
