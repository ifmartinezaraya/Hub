"""
Servidor web de NetWatch v0.3.

Endpoints:
  - GET  /                -> Panel web (dashboard)
  - GET  /login           -> Pagina de login
  - GET  /api/status      -> Estado actual de hosts + alertas
  - GET  /api/uptime      -> % de uptime por host
  - GET  /api/history     -> Historial de un host (para graficos)
  - GET  /api/hosts       -> Lista de hosts configurados
  - POST /api/hosts       -> Agregar un host nuevo
  - DELETE /api/hosts     -> Eliminar un host
  - POST /api/login       -> Iniciar sesion
  - POST /api/register    -> Registrar usuario
  - POST /api/logout      -> Cerrar sesion
  - GET  /api/report      -> Generar y descargar reporte de uptime (HTML)
  - GET  /api/users       -> Listar usuarios (solo admin)
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from .state import MonitorState
from .config_manager import ConfigManager
from .auth import AuthManager

# Carpeta donde esta el panel web (HTML)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def make_handler(state: MonitorState, config_mgr: ConfigManager, auth: AuthManager):
    """Crea el manejador de peticiones HTTP con acceso a todos los modulos."""

    class NetWatchHandler(BaseHTTPRequestHandler):

        def _get_token(self) -> str | None:
            """Extrae el token de sesion de la cookie."""
            cookie_str = self.headers.get("Cookie", "")
            cookie = SimpleCookie()
            try:
                cookie.load(cookie_str)
            except Exception:
                return None
            if "session" in cookie:
                return cookie["session"].value
            return None

        def _require_auth(self):
            """Verifica que el request venga con sesion valida. Devuelve User o None."""
            token = self._get_token()
            user = auth.verify_session(token)
            if user is None:
                self._send_json(401, {"error": "No autorizado. Inicia sesion."})
            return user

        # === ROUTING ===

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                self._serve_file("index.html", "text/html")
            elif path == "/login":
                self._serve_file("login.html", "text/html")
            elif path == "/api/status":
                user = self._require_auth()
                if user:
                    self._serve_json(200, state.snapshot())
            elif path == "/api/uptime":
                user = self._require_auth()
                if user:
                    hours = int(query.get("hours", ["24"])[0])
                    self._serve_json(200, state.storage.uptime(hours=hours))
            elif path == "/api/history":
                user = self._require_auth()
                if user:
                    name = query.get("name", [""])[0]
                    limit = int(query.get("limit", ["50"])[0])
                    self._serve_json(200, state.storage.history(name=name, limit=limit))
            elif path == "/api/hosts":
                user = self._require_auth()
                if user:
                    self._serve_json(200, config_mgr.get_hosts())
            elif path == "/api/report":
                user = self._require_auth()
                if user:
                    hours = int(query.get("hours", ["24"])[0])
                    self._serve_report(hours)
            elif path == "/api/users":
                user = self._require_auth()
                if user and user.role == "admin":
                    self._serve_json(200, auth.list_users())
                elif user:
                    self._send_json(403, {"error": "Solo admin puede ver usuarios"})
            elif path == "/api/me":
                user = self._require_auth()
                if user:
                    self._serve_json(200, {"username": user.username, "role": user.role})
            else:
                self._send(404, "text/plain; charset=utf-8", b"404 - No encontrado")

        def do_POST(self):
            parsed = urlparse(self.path)
            path = parsed.path
            body = self._read_body()

            if path == "/api/login":
                self._handle_login(body)
            elif path == "/api/register":
                self._handle_register(body)
            elif path == "/api/logout":
                self._handle_logout()
            elif path == "/api/hosts":
                user = self._require_auth()
                if user:
                    self._handle_add_host(body)
            else:
                self._send(404, "text/plain; charset=utf-8", b"404")

        def do_DELETE(self):
            parsed = urlparse(self.path)
            path = parsed.path
            body = self._read_body()

            if path == "/api/hosts":
                user = self._require_auth()
                if user:
                    self._handle_remove_host(body)
            else:
                self._send(404, "text/plain; charset=utf-8", b"404")

        # === HANDLERS ===

        def _handle_login(self, body: dict):
            username = body.get("username", "")
            password = body.get("password", "")
            token = auth.login(username, password)
            if token:
                self._send_json_with_cookie(200, {"ok": True, "message": "Login exitoso"}, token)
            else:
                self._send_json(401, {"ok": False, "error": "Usuario o contrasena incorrectos"})

        def _handle_register(self, body: dict):
            username = body.get("username", "")
            password = body.get("password", "")
            user = auth.register(username, password)
            if user:
                # Auto-login tras registro
                token = auth.login(username, password)
                self._send_json_with_cookie(201, {"ok": True, "message": f"Usuario '{username}' creado"}, token)
            else:
                self._send_json(400, {"ok": False, "error": "Username ya existe o datos invalidos (min 3 chars user, 4 chars pass)"})

        def _handle_logout(self):
            token = self._get_token()
            if token:
                auth.logout(token)
            self._send_json_with_cookie(200, {"ok": True}, "", expire=True)

        def _handle_add_host(self, body: dict):
            name = body.get("name", "").strip()
            host = body.get("host", "").strip()
            port = int(body.get("port", 80))
            if not name or not host:
                self._send_json(400, {"error": "Nombre y host son obligatorios"})
                return
            try:
                new_host = config_mgr.add_host(name, host, port)
                # Recargar la lista en el monitor.
                state.reload_hosts()
                self._send_json(201, new_host)
            except ValueError as e:
                self._send_json(400, {"error": str(e)})

        def _handle_remove_host(self, body: dict):
            name = body.get("name", "").strip()
            if not name:
                self._send_json(400, {"error": "Se requiere el nombre del host"})
                return
            removed = config_mgr.remove_host(name)
            if removed:
                state.reload_hosts()
                self._send_json(200, {"ok": True, "message": f"'{name}' eliminado"})
            else:
                self._send_json(404, {"error": f"Host '{name}' no encontrado"})

        def _serve_report(self, hours: int):
            """Genera reporte HTML de uptime y lo devuelve."""
            from .reports import ReportGenerator
            uptime_data = state.storage.uptime(hours=hours)
            rg = ReportGenerator({})
            html = rg.generate_html(uptime_data, hours)
            body = html.encode("utf-8")
            self._send(200, "text/html; charset=utf-8", body)

        # === UTILIDADES ===

        def _read_body(self) -> dict:
            """Lee el body del request como JSON."""
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length == 0:
                return {}
            raw = self.rfile.read(content_length)
            try:
                return json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                return {}

        def _serve_file(self, filename: str, content_type: str):
            """Sirve un archivo estatico desde la carpeta web/."""
            filepath = WEB_DIR / filename
            if not filepath.exists():
                self._send(404, "text/plain", b"Archivo no encontrado")
                return
            body = filepath.read_bytes()
            self._send(200, f"{content_type}; charset=utf-8", body)

        def _serve_json(self, code: int, data):
            """Envia una respuesta JSON."""
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self._send(code, "application/json; charset=utf-8", body)

        def _send_json(self, code: int, data):
            """Alias de _serve_json."""
            self._serve_json(code, data)

        def _send_json_with_cookie(self, code: int, data, token: str, expire: bool = False):
            """Envia JSON + establece/borra la cookie de sesion."""
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            if expire:
                self.send_header("Set-Cookie", "session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
            else:
                self.send_header("Set-Cookie", f"session={token}; Path=/; Max-Age=86400; HttpOnly; SameSite=Strict")
            self.end_headers()
            self.wfile.write(body)

        def _send(self, code: int, content_type: str, body: bytes):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            pass  # silenciar logs por request (activar para debug)

    return NetWatchHandler


def serve(host: str = "0.0.0.0", port: int = 8090, config_path: str = "hosts.json"):
    """Punto de entrada: arranca el monitoreo y el servidor web."""
    config_mgr = ConfigManager(config_path)
    auth = AuthManager()
    state = MonitorState(config_path=config_path)

    # Primer chequeo inmediato.
    print("Ejecutando primer chequeo de hosts...")
    state.run_once()
    state.start_background()

    httpd = ThreadingHTTPServer((host, port), make_handler(state, config_mgr, auth))
    print(f"\n  NetWatch v0.3 corriendo en:  http://localhost:{port}")
    print(f"  Login:    http://localhost:{port}/login")
    print(f"  API:      http://localhost:{port}/api/status")
    print(f"  Admin:    usuario 'admin', pass 'admin123'")
    print("  Presiona Ctrl+C para detener.\n")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo NetWatch...")
    finally:
        state.stop()
        httpd.server_close()
