from __future__ import annotations

import os
from typing import Optional

import jwt
from fastapi import Header, HTTPException

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "changeme-use-env-var")
ALGORITHM = "HS256"


def get_current_user(authorization: str = Header(...)) -> dict:
    """Require a valid Bearer JWT. Raises 401 on failure."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header.")
    token = authorization[7:]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {"id": payload["id"], "email": payload["email"]}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token.")


def get_current_user_optional(authorization: Optional[str] = Header(default=None)) -> Optional[dict]:
    """Optional auth — returns None if no/invalid token (used for /chat)."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization[7:]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {"id": payload["id"], "email": payload["email"]}
    except jwt.InvalidTokenError:
        return None
