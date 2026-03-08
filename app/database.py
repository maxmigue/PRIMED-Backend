import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

load_dotenv()

# Detectamos si existe la variable del nombre de conexión (solo en Cloud Run)
instance_connection_name = os.getenv('INSTANCE_CONNECTION_NAME')

if instance_connection_name:
    # --- CONFIGURACIÓN PARA CLOUD RUN (Unix Socket) ---
    url_object = URL.create(
        "postgresql+psycopg2",
        username=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        database=os.getenv('DB_NAME'),
        query={"host": f"/cloudsql/{instance_connection_name}"}
    )
else:
    # --- CONFIGURACIÓN LOCAL (TCP/IP) ---
    url_object = URL.create(
        "postgresql+psycopg2",
        username=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        host=os.getenv('DB_HOST'), 
        port=os.getenv('DB_PORT') or 5432,
        database=os.getenv('DB_NAME')
    )

# Creamos el engine
engine = create_engine(
    url_object,
    pool_pre_ping=True 
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()