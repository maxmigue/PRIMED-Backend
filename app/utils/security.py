# File: app\utils\security.py
# Created: 2025-07-22

from datetime import datetime, timedelta, timezone
from typing import Any
import os
from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import HTTPException, status
import secrets
import string

SECRET_KEY = os.getenv("SECRET_KEY", "default_inseguro_en_dev")  
ALGORITHM   = "HS256"
ACCESS_TTL  = timedelta(hours=12)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def generar_clave(longitud=12):
    abc = string.ascii_letters + string.digits  # puedes agregar símbolos si quieres
    return ''.join(secrets.choice(abc) for _ in range(longitud))

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)

def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or ACCESS_TTL)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )