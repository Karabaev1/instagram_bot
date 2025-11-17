# app/auth.py
from datetime import datetime, timedelta
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from jose import jwt, JWTError

from app.db import get_db
from app import models
from app.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/admin/auth", tags=["auth"])

# --- USE bcrypt_sha256 (it will prehash long passwords safely) ---
pwd_ctx = CryptContext(schemes=["bcrypt_sha256"], deprecated="auto")

def hash_password(pw: str) -> str:
    return pwd_ctx.hash(pw)

def verify_password(pw: str, stored_hash: str) -> bool:
    return pwd_ctx.verify(pw, stored_hash)

# --- pydantic schemas ---
class RegisterSuperIn(BaseModel):
    username: str
    password: str

class LoginIn(BaseModel):
    username: str
    password: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"

# JWT helper
def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    now = datetime.utcnow()
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.JWT_EXP_MINUTES)
    to_encode.update({"exp": expire, "iat": now})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

# register-super (one-time)
@router.post("/register-super", status_code=201)
def register_super(payload: RegisterSuperIn, db: Session = Depends(get_db)):
    exists = db.query(models.AdminUser).first()
    if exists:
        raise HTTPException(status_code=400, detail="Super admin already exists")
    user = models.AdminUser(username=payload.username, password_hash=hash_password(payload.password), is_super=True)
    db.add(user); db.commit(); db.refresh(user)
    return {"ok": True, "id": user.id}

# login -> JWT
@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(models.AdminUser).filter(models.AdminUser.username == payload.username, models.AdminUser.is_active == True).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_access_token({"sub": str(user.id), "username": user.username})
    return {"access_token": token, "token_type": "bearer"}
