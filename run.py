"""
Punto de arranque de NetWatch.

Ejecuta este archivo para levantar el monitor y el panel web:

    python run.py

Luego abre en tu navegador:  http://localhost:8090

En la nube (Railway, Render, etc.) usa la variable PORT automaticamente.
"""

import os
from netwatch.server import serve

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8090))
    serve(host="0.0.0.0", port=port, config_path="hosts.json")
