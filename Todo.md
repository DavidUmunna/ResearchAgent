# Feature Roadmap

---

## Feature 1 — RAG over Uploaded Documents with ChromaDB

Replace the current "read the whole file" approach with a proper
Retrieval-Augmented Generation pipeline: chunk documents on upload,
embed them into ChromaDB, and retrieve only the relevant chunks at
query time instead of dumping entire file contents into the context window.

### Why
- Current `read_file` / `extract_pdf_text` sends up to 12 000 chars raw
  to the model — large PDFs exceed the context window and waste tokens.
- ChromaDB lets the agent answer questions about any part of a document
  without reading all of it.

---

### Step-by-step Implementation

#### Step 1 — Install dependencies
```bash
pip install chromadb sentence-transformers
```
Add to `backend/requirements.txt`:
```
chromadb>=0.5.0
sentence-transformers>=3.0.0
```

---

#### Step 2 — Create `backend/tools/rag.py`
This module owns the ChromaDB client, the embedding model, and the
chunk → embed → store / query logic.

```python
# backend/tools/rag.py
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
```

---

#### Step 3 — Index documents on upload (`backend/main.py`)

In the `POST /upload` route, after saving the file to disk, extract
its text and call `index_document`.

```python
# Add near the top of main.py
from tools.rag import index_document, delete_document
from tools.pdf_parser import extract_pdf_text
from tools.file_reader import read_file as read_text_file

# Inside POST /upload, after the file is written to disk:
# --- existing code ---
stored_path = user_upload_dir / file.filename
with open(stored_path, "wb") as f:
    f.write(contents)

# --- ADD THIS ---
try:
    if file.filename.lower().endswith(".pdf"):
        text = extract_pdf_text(file.filename, upload_dir=str(user_upload_dir))
    else:
        text = read_text_file(file.filename, upload_dir=str(user_upload_dir))
    index_document(current_user["id"], file.filename, text)
except Exception:
    pass  # indexing failure must not break the upload
# ----------------
```

Also update `DELETE /files/{filename}` to call `delete_document` so
stale vectors are removed when a file is deleted:
```python
# After the file is deleted from disk:
delete_document(current_user["id"], filename)
```

---

#### Step 4 — Add `query_documents` as an agent tool (`backend/agent.py`)

**4a. Import and add to TOOLS list:**
```python
from tools.rag import query_documents as _rag_query

# Add to TOOLS list:
{
    "type": "function",
    "function": {
        "name": "query_documents",
        "description": (
            "Semantically search the user's uploaded documents and return "
            "the most relevant passages for a given query. "
            "Use this instead of read_file when the document is large or "
            "you only need specific information."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query":    {"type": "string",  "description": "What to look for."},
                "filename": {"type": "string",  "description": "Limit search to one file (optional)."},
                "n_results":{"type": "integer", "description": "Number of passages to return (default 5)."},
            },
            "required": ["query"],
        },
    },
},
```

**4b. Add to `_dispatch_tool`:**
```python
if name == "query_documents":
    user_id = args.pop("user_id", None)   # injected below
    results = _rag_query(user_id=user_id, **args)
    return json.dumps(results, ensure_ascii=False)
```

**4c. Thread `user_id` through `run_agent`:**

Change the signature of `run_agent` to accept `user_id`:
```python
async def run_agent(messages, upload_dir=None, user_id=None):
    ...
    result = await asyncio.to_thread(
        _dispatch_tool, fn_name, {**fn_args, "user_id": user_id}, upload_dir
    )
```

Update `POST /chat` in `main.py` to pass `user_id`:
```python
async for chunk in run_agent(
    messages=body.messages,
    upload_dir=str(user_upload_dir) if current_user else None,
    user_id=current_user["id"] if current_user else None,
):
```

---

#### Step 5 — Update the system prompt

Add a note so the model prefers `query_documents` over `read_file` for
large documents:
```
- For user-uploaded files, prefer query_documents over read_file unless
  you need the complete text. query_documents retrieves only the most
  relevant passages, saving context space.
```

---

#### Step 6 — Test
1. Upload a PDF via the UI.
2. Ask: *"What does [filename] say about X?"*
3. Confirm the tool pill shows `query_documents`, not `read_file`.
4. Delete the file; confirm `delete_document` removes vectors
   (re-querying should return no results).

---
---

## Feature 2 — Planning Step (Agent Reasons Before It Acts)

Add an explicit *think-before-you-act* step at the start of every agent
turn. The model writes a short internal plan (tools needed, order,
what to synthesise) before it emits any tool calls or text to the user.
This mirrors the ReAct / chain-of-thought pattern and dramatically
reduces aimless tool use.

### Why
- Without a plan, `llama-3.3-70b-versatile` sometimes calls tools in a
  random order or forgets what it was trying to find.
- A planning step produces more coherent, cited responses.

---

### Step-by-step Implementation

#### Step 1 — Add a `plan` tool to `TOOLS` in `backend/agent.py`

The model calls this tool first to declare its intent. The tool is
a no-op on the backend — its only purpose is to receive and log the plan.

```python
{
    "type": "function",
    "function": {
        "name": "plan",
        "description": (
            "ALWAYS call this tool first, before any other tool. "
            "Write a step-by-step research plan: what you need to find out, "
            "which tools you will use, and in what order. "
            "This plan is internal — the user does not see it."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Ordered list of steps you will take.",
                },
            },
            "required": ["steps"],
        },
    },
},
```

---

#### Step 2 — Handle `plan` in `_dispatch_tool`

```python
if name == "plan":
    steps = args.get("steps", [])
    # Log server-side for debugging; return acknowledgement to model
    print(f"[Agent plan] {steps}")
    return f"Plan recorded. Proceed with step 1: {steps[0] if steps else 'N/A'}"
```

The return value goes back into the conversation as a tool result so
the model knows to continue executing its plan.

---

#### Step 3 — Update the system prompt

Replace / extend `SYSTEM_PROMPT` in `agent.py`:

```python
SYSTEM_PROMPT = """You are an expert AI research assistant.

## Mandatory workflow — follow this every time:
1. PLAN   — Call the `plan` tool first. List every step you will take.
2. ACT    — Execute your plan: search the web, fetch pages, query documents.
3. ANSWER — Synthesise all findings into a clear, markdown-formatted response
             with citations (URLs or filenames).

## Tool guidance:
- Always search the web for current or factual information.
- After searching, fetch the most relevant pages for detailed content.
- For uploaded files, use query_documents (semantic search) before read_file.
- Never skip the planning step, even for simple questions.
- Be concise yet thorough. Cite sources.
"""
```

---

#### Step 4 — Stream the plan to the frontend (optional but recommended)

Currently tool calls show a pill in the UI. The `plan` tool call will
also show a pill, which is fine. If you want a richer display:

In `App.tsx`, detect `tc.tool === 'plan'` in the tool pill renderer and
show the steps as a bulleted list instead of just the tool name:

```tsx
{msg.toolCalls.map((tc, i) => (
  <div key={i} className="tool-pill">
    {tc.tool === 'plan' ? (
      <>
        <span>🧠</span>
        <span>Planning…</span>
        {Array.isArray(tc.args.steps) && (
          <ol style={{ margin: 0, paddingLeft: '1.2rem', fontSize: '0.8rem' }}>
            {(tc.args.steps as string[]).map((s, si) => <li key={si}>{s}</li>)}
          </ol>
        )}
      </>
    ) : (
      <>
        <span>⚙</span>
        <span>{tc.tool}</span>
        {!!tc.args.query && <span style={{ opacity: .7 }}>"{String(tc.args.query)}"</span>}
        {!!tc.args.url && <span style={{ opacity: .7 }}>{String(tc.args.url)}</span>}
        {!!tc.args.filename && <span style={{ opacity: .7 }}>{String(tc.args.filename)}</span>}
      </>
    )}
  </div>
))}
```

---

#### Step 5 — Increase `max_iterations` if needed

The plan step consumes one iteration. If you were at 8, bump to 10 to
keep the same effective action budget:
```python
max_iterations = 10
```

---

#### Step 6 — Test
1. Ask a multi-step question: *"Compare the latest GPT and Claude models."*
2. Confirm the first tool pill is `plan` with a list of steps.
3. Confirm subsequent tool calls follow the declared order.
4. Ask a simple factual question — confirm the model still plans even for
   simple queries (the plan will just be one step).
