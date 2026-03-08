# Script de prueba para verificar configuración de email
# Ejecutar: python -m app.test_email

import asyncio
import sys
from app.utils.email import enviar_restablecer_password, validar_configuracion_email
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_email():
    """Prueba el envío de correo de recuperación de contraseña"""
    
    print("\n" + "="*60)
    print("🧪 TEST DE CONFIGURACIÓN DE EMAIL")
    print("="*60 + "\n")
    
    # Paso 1: Validar configuración
    print("📋 Paso 1: Validando configuración de variables de entorno...")
    if not validar_configuracion_email():
        print("\n❌ ERROR: Faltan variables de entorno necesarias.")
        print("Verifica que tu archivo .env contenga:")
        print("  - EMAIL_HOST")
        print("  - EMAIL_PORT")
        print("  - EMAIL_USERNAME")
        print("  - EMAIL_PASSWORD")
        print("  - EMAIL_FROM")
        sys.exit(1)
    
    print("✅ Configuración de email validada\n")
    
    # Paso 2: Solicitar email de prueba
    email_destino = input("📧 Ingresa el email de destino para la prueba: ").strip()
    
    if not email_destino:
        print("❌ Email vacío. Cancelando prueba.")
        sys.exit(1)
    
    # Paso 3: Intentar envío
    print(f"\n📨 Paso 2: Enviando correo de prueba a {email_destino}...")
    password_prueba = "TestPassword123"
    
    try:
        await enviar_restablecer_password(email_destino, password_prueba)
        print("\n✅ ¡ÉXITO! El correo fue enviado correctamente.")
        print(f"📬 Revisa la bandeja de entrada de {email_destino}")
        print(f"🔑 Contraseña de prueba enviada: {password_prueba}")
        
    except Exception as e:
        print(f"\n❌ ERROR al enviar correo: {e}")
        print("\n🔍 Posibles causas:")
        print("  1. Contraseña de aplicación incorrecta (Gmail requiere App Password)")
        print("  2. Servidor SMTP bloqueado por firewall")
        print("  3. Credenciales incorrectas")
        print("  4. Verificación en 2 pasos no configurada en Gmail")
        print("\n💡 Solución para Gmail:")
        print("  1. Ve a https://myaccount.google.com/security")
        print("  2. Activa la verificación en 2 pasos")
        print("  3. Ve a 'Contraseñas de aplicaciones'")
        print("  4. Genera una nueva contraseña para 'Correo'")
        print("  5. Usa esa contraseña en EMAIL_PASSWORD (no tu contraseña normal)")
        sys.exit(1)
    
    print("\n" + "="*60)
    print("✅ PRUEBA COMPLETADA EXITOSAMENTE")
    print("="*60 + "\n")


if __name__ == "__main__":
    asyncio.run(test_email())
