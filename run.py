"""
Punto de arranque de NetWatch.

Ejecuta este archivo para levantar el monitor y el panel web:

    python run.py

Luego abre en tu navegador:  http://localhost:8080
"""

from netwatch.server import serve

if __name__ == "__main__":
    serve(host="0.0.0.0", port=8090, config_path="hosts.json")
