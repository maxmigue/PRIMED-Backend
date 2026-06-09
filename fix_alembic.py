#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Script to fix corrupted Alembic version table"""

from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()

# Get database URL from environment
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost/primed")

try:
    engine = create_engine(DATABASE_URL)
    
    with engine.connect() as conn:
        # Check current versions
        result = conn.execute(text("SELECT version_num FROM alembic_version;"))
        versions = result.fetchall()
        print(f"Current versions: {versions}")
        
        # Clean and reset
        conn.execute(text("DELETE FROM alembic_version;"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('a9e10e1d1945');"))
        conn.commit()
        
        print("✓ Successfully cleaned and reset to: a9e10e1d1945")
        
except Exception as e:
    print(f"✗ Error: {e}")
    exit(1)
