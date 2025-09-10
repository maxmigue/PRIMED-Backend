# File: app/routers/user.py
# Created: 2025-06-09

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from app.utils.deps import get_db, require_role
from app.models import Usuario
from app.schemas.auth import UsuarioRead, Rol, UsuarioCreate
from app.services.UsuarioService import UsuarioService
from app.utils.security import verify_password, hash_password

router = APIRouter(prefix="/usuarios", tags=["usuarios"])

# ==== Schemas locales para actualización ====


class UsuarioUpdate(BaseModel):
    nombre: Optional[str] = Field(None, min_length=1)
    email: Optional[EmailStr] = None
    telefono: Optional[str] = Field(None, min_length=3)
    rol: Optional[Rol] = None  # sólo admins deberían poder cambiarlo


class PasswordChange(BaseModel):
    actual: str = Field(..., min_length=1)
    nueva: str = Field(..., min_length=8)


class MessageResp(BaseModel):
    message: str


@router.get("/", response_model=list[UsuarioRead])
def listar_usuarios(
    db: Session = Depends(get_db), _: Usuario = Depends(require_role(Rol.admin))
):
    return db.query(Usuario).all()


@router.get("/me", response_model=UsuarioRead)
def quien_soy(
    user: Usuario = Depends(require_role(Rol.admin, Rol.medico, Rol.paciente))
):
    return user


@router.get("/medicos")
def listar_medicos_labels(db: Session = Depends(get_db)):
    return UsuarioService(db).get_medicos_labels()


@router.post("/create")
async def crear_usuario(usuario: UsuarioCreate, db: Session = Depends(get_db)):
    return await UsuarioService(db).crear_usuario(usuario)


@router.put("/{rut}", response_model=UsuarioRead)
async def actualizar_usuario_por_rut(
    rut: str,
    datos: UsuarioUpdate,
    db: Session = Depends(get_db),
    current: Usuario = Depends(require_role(Rol.admin, Rol.medico, Rol.paciente)),
):
    """
    Actualiza datos básicos por RUT.
    - Admin: puede actualizar cualquier usuario y el rol.
    - No admin: solo puede actualizar su propio registro y NO puede cambiar el rol.
    """
    user = db.query(Usuario).filter(Usuario.rut == rut).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    es_admin = current.rol == Rol.admin
    es_dueno = current.id == user.id

    if not (es_admin or es_dueno):
        raise HTTPException(
            status_code=403, detail="No autorizado para actualizar este usuario"
        )

    # Aplicar cambios permitidos
    if datos.nombre is not None:
        user.nombre = datos.nombre
    if datos.email is not None:
        user.email = datos.email
    if datos.telefono is not None:
        user.telefono = datos.telefono
    if datos.rol is not None:
        if not es_admin:
            raise HTTPException(
                status_code=403, detail="Solo un administrador puede cambiar el rol"
            )
        user.rol = datos.rol

    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.put("/{rut}/password", response_model=MessageResp)
async def cambiar_password_por_rut(
    rut: str,
    body: PasswordChange,
    db: Session = Depends(get_db),
    current: Usuario = Depends(require_role(Rol.admin, Rol.medico, Rol.paciente)),
):
    """
    Cambia la contraseña del usuario por RUT.
    - Admin: puede cambiar la contraseña sin requerir la actual.
    - No admin: solo si es su propia cuenta y debe validar la contraseña actual.
    """
    user = db.query(Usuario).filter(Usuario.rut == rut).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    es_admin = current.rol == Rol.admin
    es_dueno = current.id == user.id

    if not (es_admin or es_dueno):
        raise HTTPException(
            status_code=403, detail="No autorizado para cambiar esta contraseña"
        )

    if not es_admin:
        if not verify_password(body.actual, user.password):
            raise HTTPException(
                status_code=400, detail="La contraseña actual no es válida"
            )

    user.password = hash_password(body.nueva)
    db.add(user)
    db.commit()

    return {"message": "Contraseña actualizada"}


@router.patch(
    "/{rut}/disable", response_model=MessageResp, status_code=status.HTTP_200_OK
)
async def deshabilitar_usuario_por_rut(
    rut: str,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_role(Rol.admin)),
):
    """
    Deshabilita al usuario (activo=False). Sólo administradores.
    """
    user = db.query(Usuario).filter(Usuario.rut == rut).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    if user.activo is False:
        return {"message": "El usuario ya estaba deshabilitado"}

    user.activo = False
    db.add(user)
    db.commit()

    return {"message": "Usuario deshabilitado"}
