import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from dotenv import load_dotenv
from api.services.useService import login_user, register_user, google_login_or_register
from google.oauth2 import id_token
from google.auth.transport import requests as grequests

load_dotenv()
router = APIRouter(prefix="/auth", tags=["auth"])
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")

class LoginRequest(BaseModel):
    email: str
    password: str

class SignupRequest(BaseModel):
    email: str
    password: str

@router.post("/login")
async def login(request: LoginRequest):
    try:
        result = await login_user(request.email, request.password)
        if result:
            return result
        raise HTTPException(status_code=401, detail="Invalid email or password")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")


@router.post("/signup")
async def signup(request: SignupRequest):
    try:
        result = await register_user(request.email, request.password)
        if not result.get("success"):
            raise HTTPException(status_code=409, detail=result.get("message", "Registration failed"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Signup failed: {str(e)}")


class GoogleOAuthRequest(BaseModel):
    id_token: str

@router.post("/google-oauth")
async def google_oauth(request: GoogleOAuthRequest):
    try:
        id_info = id_token.verify_oauth2_token(
            request.id_token, grequests.Request(), GOOGLE_CLIENT_ID
        )
        email = id_info.get("email")
        if not email:
            raise HTTPException(status_code=400, detail="Email not found in token")
        if not id_info.get("email_verified"):
            raise HTTPException(status_code=400, detail="Google email not verified")
        result = await google_login_or_register(email)
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Google OAuth failed: {str(e)}")