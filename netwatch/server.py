"""
Servidor web de NetWatch.

Usa http.server (parte de la libreria estandar de Python) para servir:
  - El panel web (dashboard) en la ruta  /
  - Un API en formato JSON en la ruta     /api/status

No requiere instalar nada. Se ejecuta con:  python run.py
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from .state import MonitorState

# Carpeta donde esta el panel web (index.html)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def make_handler(state: MonitorState):
    """Crea el manejador de peticiones HTTP, con acceso al estado del monitor."""

    class NetWatchHandler(BaseHTTPRequestHandler):

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                self._serve_dashboard()
            elif path == "/api/status":
                self._serve_status()
            elif path == "/api/uptime":
                hours = int(query.get("hours", ["24"])[0])
                self._serve_json(state.storage.uptime(hours=hours))
            elif path == "/api/history":
                name = query.get("name", [""])[0]
                limit = int(query.get("limit", ["50"])[0])
                self._serve_json(state.storage.history(name=name, limit=limit))
            else:
                self._send(404, "text/plain; charset=utf-8", b"404 - No encontrado")

        def _serve_dashboard(self):
            """Envia el archivo HTML del panel."""
            index = WEB_DIR / "index.html"
            body = index.read_bytes()
            self._send(200, "text/html; charset=utf-8", body)

        def _serve_status(self):
            """Envia el estado actual de los hosts en formato JSON."""
            self._serve_json(state.snapshot())

        def _serve_json(self, data):
            """Serializa cualquier dato a JSON y lo envia."""
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self._send(200, "application/json; charset=utf-8", body)

        def _send(self, code: int, content_type: str, body: bytes):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            # Silenciamos el log ruidoso por peticion (se puede reactivar).
            pass

    return NetWatchHandler


def serve(host: str = "0.0.0.0", port: int = 8080, config_path: str = "hosts.json"):
    """Punto de entrada: arranca el monitoreo y el servidor web."""
    state = MonitorState(config_path=config_path)

    # Hacemos un primer chequeo inmediato para tener datos al abrir el panel.
    print("Ejecutando primer chequeo de hosts...")
    state.run_once()

    # Iniciamos el monitoreo periodico en segundo plano.
    state.start_background()

    httpd = ThreadingHTTPServer((host, port), make_handler(state))
    print(f"\n  NetWatch corriendo en:  http://localhost:{port}")
    print(f"  API JSON disponible en: http://localhost:{port}/api/status")
    print("  Presiona Ctrl+C para detener.\n")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo NetWatch...")
    finally:
        state.stop()
        httpd.server_close()
