# File: app\services\UsuarioService.py
# Created: 2025-07-22
from sqlalchemy.orm import Session
from app.models import Usuario
from app.schemas.auth import Rol, UsuarioCreate
from app.utils.security import hash_password, generar_clave
from app.utils.email import enviar_bienvenida  # <— envío directo
import logging as logger

log = logger.getLogger(__name__)


class UsuarioService:
    def __init__(self, db: Session, user: Usuario = None):
        self.db = db
        self.user = user

    def get_medicos_labels(self):
        if self.user is not None and self.user.rol == Rol.medico:
            return
        medicos = (
            self.db.query(Usuario.id, Usuario.nombre)
            .filter(
                Usuario.activo == True,
                Usuario.rol.in_([Rol.medico, Rol.jefe_otorrinolaringologia]),
            )
            .all()
        )

        return [{"id": id, "nombre": nombre} for id, nombre in medicos]

    async def crear_usuario(self, usuario: UsuarioCreate):
        """
        Crea el usuario, genera una contraseña temporal y envía el correo directamente.
        Si el envío de correo falla, revierte la creación (rollback).
        """
        # Genera contraseña
        password_plana = generar_clave()

        # Hashea
        hashed_password = hash_password(password_plana)

        # Crea instancia de usuario
        usuario_db = Usuario(
            nombre=usuario.nombre,
            rut=usuario.rut,
            telefono=usuario.telefono,
            email=usuario.email,
            rol=usuario.rol,
            password=hashed_password,
        )

        try:
            # Persistimos en la sesión pero sin confirmar aún
            self.db.add(usuario_db)
            self.db.flush()  # Genera el ID y mantiene el usuario en memoria

            # Intentar envío de correo
            await enviar_bienvenida(
                email=usuario_db.email,
                nombre=usuario_db.nombre,
                password_plana=password_plana,
            )

            # Si el correo se envió bien, ahora sí confirmamos
            self.db.commit()
            self.db.refresh(usuario_db)
            return usuario_db

        except Exception as e:
            # Si hay cualquier error (correo u otro), revertimos
            self.db.rollback()
            log.exception("Error al crear usuario o enviar correo: %s", e)
            raise RuntimeError("No se pudo crear el usuario: fallo en el envío de correo.")
