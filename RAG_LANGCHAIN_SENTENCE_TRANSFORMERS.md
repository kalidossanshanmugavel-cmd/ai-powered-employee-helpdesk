# RAG implementation: LangChain + SentenceTransformers

The policy RAG pipeline uses LangChain `Document` objects, `RecursiveCharacterTextSplitter`, `HuggingFaceEmbeddings`, and a FAISS vector store.

Default embedding model: `sentence-transformers/all-MiniLM-L6-v2`.

Gemini remains the helpdesk agent's LLM for reasoning and response generation. Gemini embeddings are no longer used.

## Configuration

```env
SENTENCE_TRANSFORMER_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu
RAG_CHUNK_SIZE=600
RAG_CHUNK_OVERLAP=100
```

For a supported CUDA installation, set `EMBEDDING_DEVICE=cuda`.

## Index lifecycle

The FAISS index is built lazily on the first policy search and cached in memory for the lifetime of the backend process. Restarting the backend rebuilds it from `data/documents/*.txt`. If policy files change while the backend is running, call `rebuild_vectorstore()` or restart the backend.

The first run downloads the SentenceTransformer model from Hugging Face if it is not cached. Embeddings are then generated locally; policy text is not sent to Gemini for embedding.

## Install

```bash
pip install -r requirements.txt
```

## Smoke test

Run from the `backend` directory:

```bash
python -c "from rag.retrieval import search_documents; print(search_documents('What is the work from home policy?', top_k=3))"
```

## Class-based interface

The RAG module also exposes `PolicyRAGService` in `backend/rag/retrieval.py`. Its `load()`, `build_index()`, `search()`, and `rebuild()` methods provide an object-oriented interface to the RAG pipeline. The helpdesk business service uses this class for policy retrieval.
