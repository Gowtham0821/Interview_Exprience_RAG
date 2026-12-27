from chroma import coll
from embed import generate_query_embed
def retrieve_chunks(
    question,
    top_k=5,
    company=None,
    year=None,
    role=None
):
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")
    query_embedding = generate_query_embed(question)
    filters = {}
    #print(query_embedding)
    if company:
        filters["company"] = company

    if year:
        filters["year"] = str(year)

    if role:
        filters["role"] = role

    where = None

    if len(filters) == 1:
        where = filters
    elif len(filters) > 1:
        where = {
            "$and": [
                {key: value}
                for key, value in filters.items()
            ]
        }
    if coll.count() == 0:
        return []
    results = coll.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where=where,
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )
    #print(results)
    retrieved_chunks = []

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances
    ):
        retrieved_chunks.append({
            "text": document,
            "metadata": metadata,
            "distance": distance
        })

    return retrieved_chunks