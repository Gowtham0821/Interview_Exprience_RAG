import re
from functools import lru_cache

from backend.injection.chroma import collection
from backend.injection.chunk import merge_overlap
from backend.injection.embed import generate_query_embed, generate_query_embeddings
from backend.state import RetrievalPlan, RetrievalResults, RetrievedChunk

ALIASES = {
    "jpmorgan": {"jpm", "jpmc", "jpmorgan", "jpmorganchase", "jpmorganchaseco"},
    "kla": {"kla", "klatencor"},
    "slb": {"slb", "schlumberger"},
    "sde": {"sde", "sdeintern", "softwaredevelopmentengineer", "softwaredevelopmentengineerintern"},
}


def normalize(value):
    token = re.sub(r"[^a-z0-9]", "", value.casefold())
    return next((name for name, variants in ALIASES.items() if token in variants), token)


def read_catalog(target):
    records = target.get(include=["metadatas"])["metadatas"] or []
    return {
        key: sorted({meta[key] for meta in records if meta and isinstance(meta.get(key), str)})
        for key in ("company", "year", "role")
    }


@lru_cache(maxsize=1)
def indexed_catalog():
    return read_catalog(collection())


def metadata_filter(filters, catalog):
    conditions = []
    for key, value in filters.items():
        if not value:
            continue
        values = [entry for entry in catalog[key] if normalize(entry) == normalize(str(value))]
        if not values:
            return None, False
        conditions.append({key: values[0] if len(values) == 1 else {"$in": values}})
    if len(conditions) > 1:
        return {"$and": conditions}, True
    return (conditions[0] if conditions else None), True


def _search(target, vector, top_k, where, count) -> list[RetrievedChunk]:
    if not count:
        return []
    results = target.query(
        query_embeddings=[vector], n_results=min(top_k * 3, count), where=where,
        include=["documents", "metadatas", "distances"],
    )
    chunks: list[RetrievedChunk] = []
    for identity, document, metadata, distance in zip(
        results["ids"][0], results["documents"][0], results["metadatas"][0],
        results["distances"][0],
    ):
        if not document:
            continue
        metadata = metadata or {}
        item: RetrievedChunk = {"id": identity, "text": document, "metadata": metadata, "distance": distance}
        for prior in chunks:
            if any(metadata.get(key) is None or metadata[key] != prior["metadata"].get(key)
                   for key in ("source", "page_number")):
                continue
            combined = merge_overlap(prior["text"], document, 640)
            if combined is not None:
                prior["text"] = combined
                break
        else:
            chunks.append(item)
        if len(chunks) >= top_k:
            break
    return chunks


def retrieve_chunks(search_query, top_k=5, company=None, year=None, role=None):
    if not search_query.strip():
        raise ValueError("Search query cannot be empty.")
    target = collection()
    where, found = metadata_filter({"company": company, "year": year, "role": role}, indexed_catalog())
    return _search(target, generate_query_embed(search_query), top_k, where, target.count()) if found else []


def execute_retrieval_plan(plan: RetrievalPlan) -> RetrievalResults:
    tasks = plan["retrieval_tasks"]
    if not tasks:
        return {"retrieval_results": []}
    target, catalog = collection(), indexed_catalog()
    count = target.count()
    filters = [
        metadata_filter({key: task.get(key) for key in ("company", "year", "role")}, catalog)
        for task in tasks
    ]
    queries = list(dict.fromkeys(
        task["search_query"] for task, (_, found) in zip(tasks, filters) if found and count
    ))
    vectors = dict(zip(queries, generate_query_embeddings(queries)))
    groups = [
        task | {"chunks": _search(target, vectors[task["search_query"]], task["top_k"], where, count)
                if found and count else []}
        for task, (where, found) in zip(tasks, filters)
    ]
    return {"retrieval_results": groups}
