import sqlite3
from sqlite3 import Connection
from typing import Optional
from ..model.mydb import get_db_connection


async def get_user_by_email(email: str | None) -> Optional[dict]:
    if email is None:
        return None
    conn: Connection = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"id": row["id"], "email": row["email"], "password_hash": row["password_hash"]}
    return None


async def create_user(email: str, password_hash: str) -> dict:
    conn: Connection = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (email, password_hash) VALUES (?, ?)",
        (email, password_hash),
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return {"id": user_id, "email": email}

