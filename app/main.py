# File: main.py
# Created: 2025-05-26

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import (
    auth,
    pacient,
    patology,
    user,
    psicosocial,
    medical,
    diagnostic,
    priority,
    surgery,
    causales,
    report,
    data,
)
from dotenv import load_dotenv
from app.init_user import create_initial_user

create_initial_user()

load_dotenv()

app = FastAPI()

origins = [
    "http://localhost:3000",
    "https://primed-frontend.onrender.com",
    "*"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],  # Permite todos los métodos HTTP: GET, POST, etc.
    allow_headers=["*"],  # Permite todos los encabezados
)


app.include_router(auth.router)
app.include_router(user.router)
app.include_router(pacient.router)
app.include_router(patology.router)
app.include_router(psicosocial.router)
app.include_router(medical.router)
app.include_router(diagnostic.router)
app.include_router(priority.router)
app.include_router(surgery.router)
app.include_router(causales.router)
app.include_router(report.router)
app.include_router(data.router)

# python -m uvicorn app.main:app --reload
# alembic revision --autogenerate -m "Crear tablas iniciales"
# alembic upgrade head
