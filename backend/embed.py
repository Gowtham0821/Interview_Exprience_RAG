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