from injection.chroma import coll
from injection.embed import generate_query_embed


def retrieve_chunks(
    search_query,
    top_k=5,
    company=None,
    year=None,
    role=None
):
    if not search_query or not search_query.strip():
        raise ValueError("Search query cannot be empty.")

    query_embedding = generate_query_embed(search_query)

    filters = {}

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
        n_results=min(top_k, coll.count()),
        where=where,
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    retrieved_chunks = []

    for document, metadata, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):
        retrieved_chunks.append({
            "text": document,
            "metadata": metadata,
            "distance": distance
        })

    return retrieved_chunks


def execute_retrieval_plan(agent2_output):

    retrieval_results = []

    for task in agent2_output["retrieval_tasks"]:

        chunks = retrieve_chunks(
            search_query=task["search_query"],
            top_k=task.get("top_k", 5),
            company=task.get("company"),
            year=task.get("year"),
            role=task.get("role")
        )

        retrieval_results.append({
            "company": task.get("company"),
            "year": task.get("year"),
            "role": task.get("role"),
            "topics": task.get("topics", []),
            "search_query": task["search_query"],
            "chunks": chunks
        })

    return {
        "retrieval_results": retrieval_results
    }
