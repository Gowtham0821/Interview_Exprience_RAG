import ollama
modely="qwen3-embedding:0.6b"
def generate_embed(chunks):
    text=[chunk["text"] for chunk in chunks]
    if not text:
        return []
    resp=ollama.embed(
        model=modely,
        input=text
    )
    embeddings=resp["embeddings"]
    return embeddings
def generate_query_embed(query):
    resp=ollama.embed(
        model=modely,
        input=query
    )
    return resp["embeddings"][0]
