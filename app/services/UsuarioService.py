# File: app\services\UsuarioService.py
# Created: 2025-07-22
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import NoResultFound, MultipleResultsFound
from app.models import Usuario
from app.schemas.auth import Rol, UsuarioCreate
from app.utils.security import hash_password, generar_clave, verify_password
from app.utils.email import (
    enviar_bienvenida,
)  # <— envío directo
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
            raise RuntimeError(
                "No se pudo crear el usuario: fallo en el envío de correo."
            )

    def cambiar_password(self, password_actual: str, password_nueva: str) -> None:
        """
        Cambia la contraseña del usuario autenticado (self.user).
        Valida la contraseña actual y persiste la nueva (hasheada).
        """
        if not self.user:
            raise RuntimeError("No hay usuario autenticado en el servicio.")

        try:
            # Bloqueo optimista del propio registro
            u: Usuario = (
                self.db.query(Usuario)
                .filter(Usuario.id == self.user.id, Usuario.activo == True)
                .with_for_update()
                .one()
            )

            if not verify_password(password_actual, u.password):
                raise ValueError("La contraseña actual es incorrecta.")

            u.password = hash_password(password_nueva)
            u.ultimo_acceso = func.now()  # opcional, deja traza del cambio
            self.db.commit()
        except Exception:
            self.db.rollback()
            log.exception(
                "Error al cambiar contraseña para user_id=%s",
                getattr(self.user, "id", None),
            )
            raise

    def toggle_usuario_por_id(self, usuario_id: int) -> Usuario:
        """Alterna activo (True <-> False) para el usuario indicado por id."""
        try:
            u: Usuario | None = (
                self.db.query(Usuario).filter(Usuario.id == usuario_id).first()
            )
            if not u:
                raise ValueError("Usuario no encontrado.")

            u.activo = not bool(u.activo)
            self.db.commit()
            self.db.refresh(u)
            return u
        except Exception:
            self.db.rollback()
            log.exception("Error al alternar usuario id=%s", usuario_id)
            raise

    def actualizar_perfil_self(
        self,
        *,
        nombre: str | None = None,
        telefono: str | None = None,
        email: str | None = None,
        rut: str | None = None,
    ) -> Usuario:
        """
        Permite al usuario autenticado actualizar sus propios datos básicos.
        No permite cambiar password ni estado/rol.
        """
        if not self.user:
            raise RuntimeError("No hay usuario autenticado en el servicio.")

        try:
            u: Usuario = (
                self.db.query(Usuario)
                .filter(Usuario.id == self.user.id, Usuario.activo == True)
                .one()
            )

            # Validación de unicidad de email si cambia
            if email and email != u.email:
                existe = (
                    self.db.query(Usuario)
                    .filter(Usuario.email == email, Usuario.id != u.id)
                    .first()
                )
                if existe:
                    raise ValueError("El email ya está registrado por otro usuario.")

            if nombre is not None:
                u.nombre = nombre.strip() or u.nombre
            if telefono is not None:
                u.telefono = telefono.strip()
            if email is not None:
                u.email = email.strip()
            if rut is not None:
                u.rut = rut

            self.db.commit()
            self.db.refresh(u)
            return u
        except Exception:
            self.db.rollback()
            log.exception(
                "Error al actualizar perfil para user_id=%s",
                getattr(self.user, "id", None),
            )
            raise


    def cambiar_rol(self, id: int, rol: int) -> Usuario:
        try:
            u: Usuario = (
                self.db.query(Usuario)
                .filter(Usuario.id == id)
                .one()
            )
            u.rol = rol
            self.db.commit()
            self.db.refresh(u)
            return u
        except Exception:
            self.db.rollback()
            log.exception("Error al cambiar rol para user_id=%s", id)
            raise


    def obtener_usuarios(self, limite: int = 2, offset: int = 0):

        # Conteo total para calcular páginas
        total = self.db.execute(
            select(func.count()).select_from(Usuario).where(Usuario.rol != Rol.admin)
        ).scalar_one()

        # Query paginada
        query = (
            select(
                Usuario.id, Usuario.nombre, Usuario.email, Usuario.rol, Usuario.activo
            )
            .where(Usuario.rol != Rol.admin)
            .order_by(Usuario.nombre.asc())
            .limit(limite)
            .offset(offset)
        )
        respuesta = self.db.execute(query).all()

        total_paginas = (total + limite - 1) // limite if limite else 0

        return {
            "data": [dict(row._mapping) for row in respuesta],
            "total_paginas": total_paginas,
        }

    async def cambiar_password_por_rut(self, rut: str) -> tuple[str, str]:
        """
        Cambia la contraseña por RUT y envía el email ANTES de confirmar.
        Si el envío de correo falla, revierte la creación (rollback).
        """
        password_plana = generar_clave()
        hashed_password = hash_password(password_plana)

        try:
            u: Usuario = (
                self.db.query(Usuario)
                .filter(Usuario.rut == rut)
                .one()  # puede lanzar NoResultFound / MultipleResultsFound
            )
        except NoResultFound:
            # No hay cambios que revertir ni que loggear como error
            raise
        except MultipleResultsFound:
            # Mejor propagar y manejar arriba como 409
            raise

        try:
            # Actualizar contraseña en memoria (sin commit aún)
            u.password = hashed_password
            self.db.flush()  # Genera cambios pero no confirma
            
            # Intentar envío de correo ANTES del commit
            from app.utils.email import enviar_restablecer_password
            await enviar_restablecer_password(u.email, password_plana)
            
            # Si el correo se envió bien, ahora sí confirmamos
            self.db.commit()
            return u.email, password_plana
            
        except Exception as e:
            # Si hay cualquier error (correo u otro), revertimos
            self.db.rollback()
            log.exception("Error al cambiar contraseña o enviar correo para rut=%s: %s", rut, e)
            raise RuntimeError(
                "No se pudo cambiar la contraseña: fallo en el envío de correo."
            )
