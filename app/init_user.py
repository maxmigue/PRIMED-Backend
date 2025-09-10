# File: app/init_user.py
# Created: 2025-06-10
import logging
import os

from sqlalchemy import select, exists
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dotenv import load_dotenv

from app.database import SessionLocal
from app.models import Usuario
from app.utils.security import hash_password
from app.schemas.auth import Rol  # Enum con roles

logger = logging.getLogger(__name__)


def create_initial_user() -> None:
    """
    Crea un usuario admin inicial si la tabla está vacía.
    - Idempotente: no crea nada si ya existe algún usuario.
    - Resistente a condiciones de carrera: maneja IntegrityError si otro worker crea primero.
    """
    # Asegura variables de entorno disponibles aunque main.py cargue .env después
    load_dotenv()

    # Abrimos/cerramos sesión de forma segura
    with SessionLocal() as db:  # type: Session
        try:
            # ¿Ya existe al menos un usuario?
            hay_usuarios = db.execute(
                select(exists().where(Usuario.id.isnot(None)))
            ).scalar()
            if hay_usuarios:
                logger.info("Ya existen usuarios. No se crea ninguno.")
                return

            nombre = os.getenv("ADMIN_NAME", "admin")
            email = os.getenv("ADMIN_EMAIL", "admin@example.com")
            password = os.getenv("ADMIN_PASSWORD", "12345678")
            rut = os.getenv("ADMIN_RUT", "12345678-9")
            telefono = os.getenv("ADMIN_PHONE", "999999999")
            rol = Rol.admin  # Se mantiene la lógica original

            hashed_pw = hash_password(password)

            new_user = Usuario(
                nombre=nombre,
                email=email,
                rut=rut,
                telefono=telefono,
                password=hashed_pw,
                rol=rol,
                activo=True,
            )

            db.add(new_user)
            db.commit()
            logger.info("Usuario inicial creado: %s", email)

        except IntegrityError:
            # Si otro proceso/worker creó el usuario mientras tanto (único por email/lo que corresponda)
            db.rollback()
            logger.info(
                "Otro proceso creó el usuario inicial primero. No se requiere acción."
            )
        except Exception as e:
            db.rollback()
            logger.exception("Error al crear usuario inicial: %s", e)
