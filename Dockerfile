FROM python:3.11-slim

WORKDIR /app

# Copiar todo el proyecto
COPY . .

# Puerto (lo asigna la plataforma via $PORT)
ENV PORT=8090
EXPOSE 8090

# Ejecutar
CMD ["python", "run.py"]
