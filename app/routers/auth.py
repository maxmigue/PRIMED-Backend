# File: app/routers/auth.py
# Created: 2025-08-09

from datetime import datetime, timedelta, timezone
import os
from typing import Optional, Literal

from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.models import Usuario
from app.utils.security import verify_password, create_access_token
from app.utils.deps import get_current_user, get_db

router = APIRouter(prefix="/auth", tags=["auth"])

# ==== Schemas ====

class LoginRequest(BaseModel):
    rut: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)

class MessageResp(BaseModel):
    message: str

class SessionResp(BaseModel):
    id: int
    user: str
    rol: str

# ==== Helpers ====

def _cookie_settings() -> dict:
    """
    Centraliza flags de la cookie. Por defecto mantiene tu comportamiento:
    - secure=True (cámbialo via env en dev)
    - samesite="none" (útil para front en otro dominio con HTTPS)
    - domain opcional via env
    """
    env = os.getenv("ENV", "").lower()
    is_dev = env in {"dev", "development", "local"}

    secure_default = not is_dev  # True salvo en dev/local
    secure = os.getenv("COOKIE_SECURE", "1" if secure_default else "0") == "1"

    samesite: Literal["lax", "strict", "none"]
    samesite = os.getenv("COOKIE_SAMESITE", "none").lower()
    if samesite not in {"lax", "strict", "none"}:
        samesite = "none"

    domain: Optional[str] = os.getenv("COOKIE_DOMAIN") or None
    path = os.getenv("COOKIE_PATH", "/")

    max_age = int(os.getenv("COOKIE_MAX_AGE", "3600"))  # 1h por defecto

    return {
        "secure": secure,
        "samesite": samesite,
        "domain": domain,
        "path": path,
        "max_age": max_age,
        "httponly": True,
    }

def _now_utc() -> datetime:
    return datetime.now(timezone.utc)

def _role_to_str(role_val) -> str:
    # Soporta Enum o str plano
    try:
        return role_val.value  # Enum
    except AttributeError:
        return str(role_val)

# ==== Routes ====

@router.post("/login", response_model=MessageResp, status_code=status.HTTP_200_OK)
def login(
    login_in: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    rut = login_in.rut.strip()
    user: Optional[Usuario] = db.query(Usuario).filter(Usuario.rut == rut, Usuario.activo.is_(True)).first()

    if not user or not verify_password(login_in.password, user.password):
        # Mensaje genérico = sin enumeración de usuario
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
        )

    # Payload JWT (mantiene tu lógica)
    token = create_access_token({
        "sub": str(user.id),
        "rol": _role_to_str(user.rol),
    })

    # Cookie HttpOnly con expiración
    c = _cookie_settings()
    expires = _now_utc() + timedelta(seconds=c["max_age"])
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=c["httponly"],
        secure=c["secure"],
        samesite=c["samesite"],
        max_age=c["max_age"],
        expires=int(expires.timestamp()),  # por compatibilidad
        domain=c["domain"],
        path=c["path"],
    )

    return {"message": "Inicio de sesión exitoso"}

@router.post("/logout", response_model=MessageResp)
def logout(response: Response):
    # Para borrar de forma fiable, usa los mismos atributos
    c = _cookie_settings()
    response.delete_cookie(
        key="access_token",
        domain=c["domain"],
        path=c["path"],
    )
    return {"message": "Sesión cerrada"}

@router.get("/session", response_model=SessionResp)
def check_session(user: Usuario = Depends(get_current_user)):
    return {
        "user": user.nombre,
        "rol": _role_to_str(user.rol),
        "id": user.id,
    }
