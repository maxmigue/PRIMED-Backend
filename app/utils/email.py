# File: app/utils/email.py
# Created: 2025-08-10

import os
from email.message import EmailMessage
from dotenv import load_dotenv
import aiosmtplib

load_dotenv()

# ==== Configuración de correo desde variables de entorno ====
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USERNAME = os.getenv("EMAIL_USERNAME")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_FROM = os.getenv("EMAIL_FROM", EMAIL_USERNAME)


async def send_email_async(to_email: str, subject: str, body: str):
    """
    Envío genérico de correo asincrónico usando aiosmtplib.
    """
    if not all([EMAIL_HOST, EMAIL_PORT, EMAIL_USERNAME, EMAIL_PASSWORD, EMAIL_FROM]):
        raise RuntimeError("Faltan variables de entorno para el envío de correo")

    message = EmailMessage()
    message["From"] = EMAIL_FROM
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    await aiosmtplib.send(
        message,
        hostname=EMAIL_HOST,
        port=EMAIL_PORT,
        start_tls=True,
        username=EMAIL_USERNAME,
        password=EMAIL_PASSWORD,
        timeout=30,
    )


async def enviar_bienvenida(email: str, nombre: str, password_plana: str):
    """
    Envío de correo de bienvenida con la contraseña temporal.
    """
    subject = "Tu cuenta ha sido creada"
    body = (
        f"Hola {nombre},\n\n"
        "Tu cuenta fue creada exitosamente.\n\n"
        f"Contraseña temporal: {password_plana}\n\n"
        "Por seguridad, inicia sesión y cambia tu contraseña cuanto antes.\n"
        "Saludos."
    )
    await send_email_async(email, subject, body)


async def enviar_restablecer_password(email: str, password_plana: str):
    """
    Envío de correo para restablecer contraseña.
    """
    subject = "Restablecer contraseña"
    body = (
        f"Hola,\n\n"
        "Has solicitado restablecer tu contraseña.\n\n"
        f"Contraseña temporal: {password_plana}\n\n"
        "Por seguridad, inicia sesión y cambia tu contraseña cuanto antes.\n"
        "Saludos."
    )
    await send_email_async(email, subject, body)