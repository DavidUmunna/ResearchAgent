from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.middleware.auth import get_current_user
from api.repository import conversationRepository

router = APIRouter(prefix="/conversations", tags=["conversations"])


class CreateConversationRequest(BaseModel):
    title: str = "New Research"


@router.post("/")
async def create_conversation(req: CreateConversationRequest, user: dict = Depends(get_current_user)):
    return await conversationRepository.create_conversation(user["id"], req.title)


@router.get("/")
async def list_conversations(user: dict = Depends(get_current_user)):
    return await conversationRepository.get_conversations(user["id"])


@router.get("/{conversation_id}/messages")
async def get_messages(conversation_id: int, user: dict = Depends(get_current_user)):
    owner = await conversationRepository.get_conversation_owner(conversation_id)
    if owner is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if owner != user["id"]:
        raise HTTPException(status_code=403, detail="Access denied.")
    return await conversationRepository.get_messages(conversation_id)
