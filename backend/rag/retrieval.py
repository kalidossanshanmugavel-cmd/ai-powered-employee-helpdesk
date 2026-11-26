"""LangChain policy retrieval with local SentenceTransformer embeddings."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "documents"
EMBEDDING_MODEL = os.getenv(
    "SENTENCE_TRANSFORMER_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2",
)
CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "600"))
CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "100"))


def load_documents() -> list[Document]:
    """Load policy text files as LangChain Documents."""
    documents: list[Document] = []
    if not DATA_DIR.exists():
        return documents

    for path in sorted(DATA_DIR.glob("*.txt")):
        content = path.read_text(encoding="utf-8").strip()
        if content:
            documents.append(
                Document(page_content=content, metadata={"source": path.name})
            )
    return documents


@lru_cache(maxsize=1)
def get_vectorstore() -> FAISS | None:
    """Build and cache the in-memory FAISS vector index."""
    documents = load_documents()
    if not documents:
        return None

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(documents)

    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": os.getenv("EMBEDDING_DEVICE", "cpu")},
        encode_kwargs={"normalize_embeddings": True},
    )
    return FAISS.from_documents(chunks, embeddings)


def search_documents(question: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve the most relevant policy chunks by semantic similarity."""
    if not question or not question.strip() or top_k <= 0:
        return []

    vectorstore = get_vectorstore()
    if vectorstore is None:
        return []

    matches = vectorstore.similarity_search_with_relevance_scores(
        question.strip(), k=top_k
    )
    return [
        {
            "source": document.metadata.get("source", "unknown"),
            "content": document.page_content,
            "score": round(float(score), 4),
        }
        for document, score in matches
    ]


def rebuild_vectorstore() -> None:
    """Clear the cached index; the next search rebuilds it from policy files."""
    get_vectorstore.cache_clear()


class PolicyRAGService:
    """Class-based RAG interface used by the helpdesk agent."""
    def load(self) -> list[Document]:
        return load_documents()

    def build_index(self) -> FAISS | None:
        return get_vectorstore()

    def search(self, question: str, top_k: int = 3) -> list[dict[str, Any]]:
        return search_documents(question, top_k)

    def rebuild(self) -> None:
        rebuild_vectorstore()


policy_rag_service = PolicyRAGService()
