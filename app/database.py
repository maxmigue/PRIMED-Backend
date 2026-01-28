import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL # 
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

load_dotenv()

url_object = URL.create(
    "postgresql",
    username=os.getenv('DB_USER'),
    password=os.getenv('DB_PASSWORD'), 
    host=os.getenv('DB_HOST'),
    port=os.getenv('DB_PORT') or 5432, 
    database=os.getenv('DB_NAME')
)

engine = create_engine(
    url_object,
    connect_args={"sslmode": "prefer"} 
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()