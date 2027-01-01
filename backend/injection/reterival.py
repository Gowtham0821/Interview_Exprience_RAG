"""Compatibility import for the original retrieval module spelling."""
from backend.injection.retrieval import execute_retrieval_plan, retrieve_chunks

__all__ = ["execute_retrieval_plan", "retrieve_chunks"]
