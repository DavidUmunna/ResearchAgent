from __future__ import annotations

from ..model.mydb import get_db_connection


async def create_conversation(user_id: int, title: str = "New Research") -> dict:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO conversations (user_id, title) VALUES (?, ?)",
        (user_id, title),
    )
    conn.commit()
    conv_id = cursor.lastrowid
    conn.close()
    return {"id": conv_id, "user_id": user_id, "title": title}


async def get_conversations(user_id: int) -> list[dict]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM conversations WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


async def get_conversation_owner(conversation_id: int) -> int | None:
    """Return the user_id that owns this conversation, or None if not found."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM conversations WHERE id = ?", (conversation_id,))
    row = cursor.fetchone()
    conn.close()
    return row["user_id"] if row else None


async def add_message(conversation_id: int, role: str, content: str) -> dict:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)",
        (conversation_id, role, content),
    )
    conn.commit()
    msg_id = cursor.lastrowid
    conn.close()
    return {"id": msg_id, "conversation_id": conversation_id, "role": role, "content": content}


async def get_messages(conversation_id: int) -> list[dict]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
        (conversation_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
