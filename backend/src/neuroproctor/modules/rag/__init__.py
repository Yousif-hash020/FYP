"""Hybrid RAG module for NeuroProctor."""

from neuroproctor.modules.rag.bm25 import BM25Index
from neuroproctor.modules.rag.contracts import (
    Citation,
    DocumentChunk,
    RAGQueryResult,
)
from neuroproctor.modules.rag.hybrid_retriever import HybridRAGRetriever
from neuroproctor.modules.rag.vector_index import VectorIndex

__all__ = [
    "BM25Index",
    "Citation",
    "DocumentChunk",
    "HybridRAGRetriever",
    "RAGQueryResult",
    "VectorIndex",
]
