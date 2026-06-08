"""main.py — FastAPI server for the AI Research Assistant."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()
from tools.rag import index_document, delete_document
from tools.pdf_parser import extract_pdf_text
from tools.file_reader import read_file as read_text_file
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
from api.controllers import authController
from api.controllers import conversationController
from api.middleware.auth import get_current_user, get_current_user_optional
from api.model.mydb import init_db
from api.repository import conversationRepository, uploadRepository
from agent import run_agent

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Research Agent API")

@app.on_event("startup")
def startup():
    init_db()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------
class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    conversation_id: Optional[int] = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}

app.include_router(authController.router)
app.include_router(conversationController.router)


@app.post("/chat")
async def chat(req: ChatRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    """Stream the agent response. Persists messages when a conversation_id is provided."""
    upload_dir: Optional[str] = None
    if user:
        user_upload_dir = UPLOAD_DIR / str(user["id"])
        user_upload_dir.mkdir(exist_ok=True)
        upload_dir = str(user_upload_dir)

    # Persist the incoming user message
    if user and req.conversation_id:
        last_user = next((m for m in reversed(req.messages) if m.role == "user"), None)
        if last_user:
            await conversationRepository.add_message(req.conversation_id, "user", last_user.content)

    messages = [m.model_dump() for m in req.messages]
    conversation_id = req.conversation_id if user else None

    async def stream_and_persist():
        full_content: list[str] = []
        async for chunk in run_agent(messages, upload_dir=upload_dir):
            yield chunk
            try:
                event = json.loads(chunk)
                if event.get("type") == "text":
                    full_content.append(event.get("content", ""))
            except Exception:
                pass
        if conversation_id and full_content:
            await conversationRepository.add_message(
                conversation_id, "assistant", "".join(full_content)
            )

    return EventSourceResponse(stream_and_persist())


@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    try:
        allowed_extensions = {".pdf", ".txt", ".md", ".csv"}
        ext = Path(file.filename).suffix.lower()
        if ext not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"File type '{ext}' not supported. Allowed: {allowed_extensions}",
            )
        
        safe_name = Path(file.filename).name
        user_dir = UPLOAD_DIR / str(user["id"])
        user_dir.mkdir(exist_ok=True)
        dest = user_dir / safe_name
        with dest.open("wb") as out:
            shutil.copyfileobj(file.file, out)
        await uploadRepository.create_upload(user["id"], safe_name, str(dest))
    
        # Index the document in ChromaDB
        if ext == ".pdf":
            text = extract_pdf_text(file.filename, upload_dir=str(user_dir))
        else:
           text = read_text_file(file.filename, upload_dir=str(user_dir))
        index_document(user["id"], safe_name, text)
        
        return JSONResponse({"filename": safe_name, "message": "File uploaded successfully."})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File upload failed: {e}")

@app.get("/files")
async def list_files(user: dict = Depends(get_current_user)):
    uploads = await uploadRepository.get_uploads(user["id"])
    return {"files": [u["filename"] for u in uploads]}


@app.delete("/files/{filename}")
async def delete_file(filename: str, user: dict = Depends(get_current_user)):
    safe_name = Path(filename).name
    stored_path = await uploadRepository.delete_upload(user["id"], safe_name)
    if stored_path is None:
        raise HTTPException(status_code=404, detail="File not found or access denied.")
    path = Path(stored_path)
    if path.exists():
        os.remove(path)
    delete_document(user["id"], safe_name)
    return {"message": f"'{safe_name}' deleted."}


@app.get("/")
async def root():
    return {"message": "Research Agent API — visit /docs for documentation."}

