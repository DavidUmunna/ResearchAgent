import os
import bcrypt
import jwt
from ..repository import userRepository

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "changeme-use-env-var")
ALGORITHM = "HS256"


async def login_user(email: str | None, password: str | None) -> dict | None:
    if not email or not password:
        return None
    userData = await userRepository.get_user_by_email(email)
    if userData and bcrypt.checkpw(password.encode("utf-8"), userData["password_hash"].encode("utf-8")):
        token = jwt.encode(
            {"id": userData["id"], "email": userData["email"]},
            SECRET_KEY,
            algorithm=ALGORITHM,
        )
        return {"success": True, "token": token}
    return None


async def register_user(email: str, password: str) -> dict:
    existing = await userRepository.get_user_by_email(email)
    if existing:
        return {"success": False, "message": "Email already registered"}
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    user = await userRepository.create_user(email, password_hash)
    token = jwt.encode(
        {"id": user["id"], "email": email},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    return {"success": True, "message": "User registered successfully", "user_id": user["id"], "token": token}


async def google_login_or_register(email: str) -> dict:
    user = await userRepository.get_user_by_email(email)
    if not user:
        user = await userRepository.create_user(email, "")  # no password for Google users
    token = jwt.encode(
        {"id": user["id"], "email": email},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    return {"success": True, "token": token}
