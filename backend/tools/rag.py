from __future__ import annotations
import os, re
from pathlib import Path
import chromadb
from chromadb.utils import embedding_functions

_DB_PATH   = str(Path(__file__).parent.parent / "chroma_db")
_MODEL     = "all-MiniLM-L6-v2"          # fast, 384-dim, runs locally
_CHUNK_SZ  = 512                          # characters per chunk
_CHUNK_OVL = 64                           # overlap between chunks

_client  = chromadb.PersistentClient(path=_DB_PATH)
_embedder = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=_MODEL)


def _collection_for(user_id: int):
    """One ChromaDB collection per user (isolated by user_id)."""
    return _client.get_or_create_collection(
        name=f"user_{user_id}",
        embedding_function=_embedder,
    )


def _chunk(text: str) -> list[str]:
    """Split text into overlapping character chunks."""
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i : i + _CHUNK_SZ])
        i += _CHUNK_SZ - _CHUNK_OVL
    return chunks


def index_document(user_id: int, filename: str, text: str) -> int:
    """
    Chunk `text`, embed, and upsert into the user's collection.
    Returns the number of chunks stored.
    Safe to call again on re-upload (upsert by chunk id).
    """
    col    = _collection_for(user_id)
    chunks = _chunk(text)
    ids    = [f"{filename}::chunk::{i}" for i in range(len(chunks))]
    metas  = [{"filename": filename, "chunk": i} for i in range(len(chunks))]
    col.upsert(ids=ids, documents=chunks, metadatas=metas)
    return len(chunks)


def query_documents(user_id: int, query: str, n_results: int = 5,
                    filename: str | None = None) -> list[dict]:
    """
    Retrieve the top-n most relevant chunks for `query`.
    Optionally filter to a single `filename`.
    Returns list of {filename, chunk_index, text, distance}.
    """
    col = _collection_for(user_id)
    where = {"filename": filename} if filename else None
    res = col.query(
        query_texts=[query],
        n_results=n_results,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    results = []
    for doc, meta, dist in zip(
        res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        results.append({
            "filename":    meta["filename"],
            "chunk_index": meta["chunk"],
            "text":        doc,
            "distance":    round(dist, 4),
        })
    return results


def delete_document(user_id: int, filename: str) -> None:
    """Remove all chunks for `filename` from the user's collection."""
    col = _collection_for(user_id)
    col.delete(where={"filename": filename})