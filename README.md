# PRIMED Backend

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Python](https://img.shields.io/badge/Python-3.10+-blue?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

Backend para el sistema PRIMED, desarrollado con FastAPI y PostgreSQL.

## Documentacion API

- Guia de API del backend: `API.md`
- Swagger UI (al ejecutar el servidor): `http://localhost:8000/docs`
- ReDoc (al ejecutar el servidor): `http://localhost:8000/redoc`

## Características Principales

- Autenticación y autorización de usuarios
- Gestión de pacientes
- Manejo de diagnósticos médicos
- Gestión de patologías
- Evaluación psicosocial
- Priorización de casos
- Gestión de cirugías
- Generación de reportes

## Requisitos Previos

- Python 3.10 o superior
- PostgreSQL 12 o superior
- pip (gestor de paquetes de Python)
- Entorno virtual (recomendado)

## Instalación

1. Clonar el repositorio:
   ```bash
   git clone [URL_DEL_REPOSITORIO]
   cd backend-python
   ```

2. Crear y activar un entorno virtual:
   ```bash
   python -m venv venv
   source venv/bin/activate  # En Windows: venv\Scripts\activate
   ```

3. Instalar dependencias:
   ```bash
   pip install -r requirements.txt
   ```

4. Configurar variables de entorno:
   Crear un archivo `.env` en la raíz del proyecto con las siguientes variables:
   ```
   DB_USER=tu_usuario
   DB_PASSWORD=tu_contraseña
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=primed_db
   SECRET_KEY=tu_clave_secreta
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=30
   ```

5. Inicializar la base de datos:
   ```bash
   alembic upgrade head
   ```

## Ejecución

Para iniciar el servidor de desarrollo:

```bash
uvicorn app.main:app --reload
```

El servidor estará disponible en `http://localhost:8000`


## Estructura del Proyecto

```
backend-python/
├── alembic/           # Migraciones de base de datos
├── app/               # Código fuente de la aplicación
│   ├── const/         # Constantes y configuraciones
│   ├── routers/       # Rutas de la API
│   ├── schemas/       # Esquemas Pydantic
│   ├── services/      # Lógica de negocio
│   ├── database.py    # Configuración de la base de datos
│   ├── main.py        # Punto de entrada de la aplicación
│   └── models.py      # Modelos de SQLAlchemy
├── .env.example      # Plantilla de variables de entorno
├── alembic.ini       # Configuración de Alembic
├── requirements.txt  # Dependencias del proyecto
└── README.md         # Este archivo
```

## Variables de Entorno

| Variable | Descripción | Valor por Defecto |
|----------|-------------|-------------------|
| DB_USER | Usuario de la base de datos | - |
| DB_PASSWORD | Contraseña de la base de datos | - |
| DB_HOST | Host de la base de datos | localhost |
| DB_PORT | Puerto de la base de datos | 5432 |
| DB_NAME | Nombre de la base de datos | primed_db |
| SECRET_KEY | Clave secreta para JWT | - |
| ALGORITHM | Algoritmo para JWT | HS256 |
| ACCESS_TOKEN_EXPIRE_MINUTES | Tiempo de expiración del token | 30 |
