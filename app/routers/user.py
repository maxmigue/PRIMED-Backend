# =============================
# app/routers/user.py
# =============================
from typing import Optional

from fastapi import BackgroundTasks, APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from app.utils.deps import get_db, require_role, get_current_user
from app.models import Usuario
from app.schemas.auth import UsuarioRead, Rol, UsuarioCreate
from app.services.UsuarioService import UsuarioService
from app.utils.security import verify_password
from sqlalchemy.exc import NoResultFound, MultipleResultsFound
from app.utils.email import enviar_restablecer_password


router = APIRouter(prefix="/usuarios", tags=["usuarios"])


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


# ===== NUEVOS Schemas específicos para /me =====
class PasswordChangeSelf(BaseModel):
    actual: str = Field(..., min_length=8)
    nueva: str = Field(..., min_length=8)


class PerfilUpdate(BaseModel):
    rut: Optional[str] = Field(None, min_length=8)
    nombre: Optional[str] = Field(None, min_length=1)
    email: Optional[EmailStr] = None
    telefono: Optional[str] = Field(None, min_length=3)


@router.get("/", response_model=list[UsuarioRead])
def listar_usuarios(
    db: Session = Depends(get_db), _: Usuario = Depends(require_role(Rol.admin))
):
    return db.query(Usuario).all()


@router.get("/me", response_model=UsuarioRead)
def quien_soy(
    user: Usuario = Depends(get_current_user)
):
    return user

@router.get("/me/info")
def quien_soy_info(
    user: Usuario = Depends(get_current_user)
):
    return {
        "nombre": user.nombre,
        "rut": user.rut,
        "email": user.email,
        "telefono": user.telefono,
    }


# ===== NUEVOS endpoints /me =====
@router.patch(
    "/me/password", response_model=MessageResp, status_code=status.HTTP_200_OK
)
async def cambiar_mi_password(
    body: PasswordChangeSelf,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_user),
):
    service = UsuarioService(db=db, user=current)
    
    if not verify_password(body.actual, current.password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual no es válida",
        )
    try:
        service.cambiar_password(body.actual, body.nueva)
        return {"message": "Contraseña actualizada"}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.patch("/me", response_model=UsuarioRead)
async def actualizar_mi_perfil(
    datos: PerfilUpdate,
    db: Session = Depends(get_db),
    current: Usuario = Depends(get_current_user),
):
    service = UsuarioService(db=db, user=current)
    try:
        updated = service.actualizar_perfil_self(
            nombre=datos.nombre,
            telefono=datos.telefono,
            email=datos.email,
            rut=datos.rut,
        )
        return updated
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
@router.put("/rol/{id}/{rol}")
def cambiar_rol(id: int, rol: int, db: Session = Depends(get_db), _: Usuario = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia))):
    return UsuarioService(db).cambiar_rol(id, rol)


@router.get("/medicos")
def listar_medicos_labels(db: Session = Depends(get_db)):
    return UsuarioService(db).get_medicos_labels()


@router.post("/create")
async def crear_usuario(
    usuario: UsuarioCreate,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia, Rol.medico, Rol.enfermero_a))
):
    return await UsuarioService(db).crear_usuario(usuario)


@router.put("/{rut}/reset-password", response_model=MessageResp)
async def cambiar_password_por_rut(
    rut: str,
    db: Session = Depends(get_db),
):
    """
    Endpoint para restablecer la contraseña de un usuario por RUT.
    Genera una nueva contraseña temporal y la envía por correo electrónico.
    
    CORREGIDO: Ahora el servicio maneja el envío de email internamente (igual que crear_usuario).
    Si el email falla, hace rollback automático de la contraseña.
    """
    svc = UsuarioService(db)

    try:
        # El servicio ahora es async y maneja el email internamente
        email, _ = await svc.cambiar_password_por_rut(rut)
        
        return {"message": f"Contraseña actualizada y enviada a {email}"}
        
    except NoResultFound:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    except MultipleResultsFound:
        raise HTTPException(status_code=409, detail="RUT duplicado en la base de datos")
    except RuntimeError as e:
        # Error del servicio (generalmente fallo en envío de correo)
        raise HTTPException(
            status_code=500, 
            detail=str(e)
        )
    except Exception as e:
        # Cualquier otro error inesperado
        raise HTTPException(
            status_code=500,
            detail=f"Error inesperado al procesar la solicitud: {str(e)}"
        )


@router.patch("/state/{id}", response_model=MessageResp, status_code=status.HTTP_200_OK)
def cambiar_estado_usuario(  # <- def para no bloquear el loop con DB síncrona
    id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia)),
):
    """
    Alterna el estado del usuario (activo True <-> False). Sólo administradores.
    """
    svc = UsuarioService(db)
    try:
        u = svc.toggle_usuario_por_id(id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return {
        "message": "Usuario habilitado" if u.activo else "Usuario deshabilitado",
    }


@router.get("/all")
async def obtener_usuarios(
    page: int = Query(1, ge=1),
    limite: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
    user: Usuario = Depends(require_role(Rol.admin, Rol.jefe_otorrinolaringologia)),
):
    offset = (page - 1) * limite
    return UsuarioService(db, user).obtener_usuarios(limite=limite, offset=offset)
