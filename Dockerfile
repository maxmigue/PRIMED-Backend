# Usa una imagen base de Python optimizada
FROM python:3.11-slim

# Establece el directorio de trabajo
WORKDIR /app

# Instala dependencias del sistema necesarias para compilar paquetes
# psycopg2-binary, scipy, numba, lightgbm requieren compiladores y librerías
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copia el archivo de dependencias
COPY requirements.txt .

# Instala las dependencias de Python
# Usamos --no-cache-dir para reducir el tamaño de la imagen
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copia todo el código de la aplicación
COPY . .

# Crea directorios necesarios si no existen
RUN mkdir -p modelo-ai alembic/versions

# Expone el puerto en el que correrá FastAPI
EXPOSE 8000

# Comando de inicio con Uvicorn
# --host 0.0.0.0 permite conexiones externas al contenedor
# --port 8000 es el puerto estándar
# --workers 4 para manejar múltiples peticiones concurrentes (ajustable según recursos)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--proxy-headers", "--forwarded-allow-ips", "*"]

