# -*- coding: utf-8 -*-
# File: main.py
# Created: 2025-05-26

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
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
    diagnostico,
)
from dotenv import load_dotenv
from app.init_user import create_initial_user
from app.services.PredictorAI import PredictorAI
from app.database import SessionLocal
import logging

create_initial_user()

load_dotenv()

# ==== Configuracion de Logging ====
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # Logs en consola
    ]
)
logger = logging.getLogger(__name__)

# Contexto de ciclo de vida de la aplicacion
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Maneja el ciclo de vida de la aplicacion: startup y shutdown"""
    # Startup: Cargar modelos ML al iniciar el servidor
    print("Iniciando carga de modelos ML...")
    try:
        db = SessionLocal()
        predictor = PredictorAI(db)
        
        # Cargar modelo de prediccion
        app.state.ml_model = predictor.load_model("modelo-ai/optimized_lgbm_model.txt")
        print("Modelo de prediccion cargado exitosamente")
        
        # Cargar explainer SHAP
        app.state.shap_explainer = predictor.load_explainer("modelo-ai/SHAP-explainer.pkl")
        print("Explainer SHAP cargado exitosamente")
        
        db.close()
    except Exception as e:
        print(f"Error al cargar modelos ML: {e}")
        app.state.ml_model = None
        app.state.shap_explainer = None
    
    yield  # Aqui la aplicacion esta corriendo
    
    # Shutdown: Limpiar recursos si es necesario
    print("Cerrando aplicacion...")
    app.state.ml_model = None
    app.state.shap_explainer = None

app = FastAPI(lifespan=lifespan)

origins = [
    "http://localhost:3000",
    "http://10.169.194.119:3000",
    "https://primed-frontend-959154696944.us-central1.run.app",
    "https://primedia.cl",
    "https://hcsba.primedia.cl",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],  # Permite todos los metodos HTTP: GET, POST, etc.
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
app.include_router(diagnostico.router)

# python -m uvicorn app.main:app --reload
# alembic revision --autogenerate -m "Crear tablas iniciales"
# alembic upgrade head
