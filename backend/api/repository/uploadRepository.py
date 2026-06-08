from __future__ import annotations

from ..model.mydb import get_db_connection


async def create_upload(user_id: int, filename: str, stored_path: str) -> dict:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO uploads (user_id, filename, stored_path) VALUES (?, ?, ?)",
        (user_id, filename, stored_path),
    )
    conn.commit()
    upload_id = cursor.lastrowid
    conn.close()
    return {"id": upload_id, "user_id": user_id, "filename": filename, "stored_path": stored_path}


async def get_uploads(user_id: int) -> list[dict]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM uploads WHERE user_id = ?", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


async def delete_upload(user_id: int, filename: str) -> str | None:
    """Delete the DB record and return the stored_path if the file belonged to this user."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT stored_path FROM uploads WHERE user_id = ? AND filename = ?",
        (user_id, filename),
    )
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    stored_path = row["stored_path"]
    cursor.execute(
        "DELETE FROM uploads WHERE user_id = ? AND filename = ?",
        (user_id, filename),
    )
    conn.commit()
    conn.close()
    return stored_path
