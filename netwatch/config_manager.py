"""
Gestor de configuracion de NetWatch.

Permite agregar, eliminar y listar hosts desde el panel web (sin
editar hosts.json a mano). Los cambios se persisten al archivo.
"""

import json
import threading
from pathlib import Path


class ConfigManager:
    """Lee y escribe hosts.json de forma segura (thread-safe)."""

    def __init__(self, config_path: str = "hosts.json"):
        self.config_path = Path(config_path)
        self._lock = threading.Lock()
        self._ensure_exists()

    def _ensure_exists(self) -> None:
        """Si el archivo no existe, crea uno con valores por defecto."""
        if not self.config_path.exists():
            default = {
                "check_interval_seconds": 10,
                "timeout_seconds": 3,
                "hosts": []
            }
            self._write(default)

    def _read(self) -> dict:
        with open(self.config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data: dict) -> None:
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")

    def get_hosts(self) -> list[dict]:
        """Devuelve la lista actual de hosts."""
        with self._lock:
            return self._read().get("hosts", [])

    def add_host(self, name: str, host: str, port: int) -> dict:
        """
        Agrega un host nuevo. Devuelve el host agregado.
        Lanza ValueError si ya existe uno con el mismo nombre.
        """
        with self._lock:
            data = self._read()
            hosts = data.get("hosts", [])

            # Verificar que no exista ya
            for h in hosts:
                if h["name"].lower() == name.lower():
                    raise ValueError(f"Ya existe un host con el nombre '{name}'")

            new_host = {"name": name, "host": host, "port": port}
            hosts.append(new_host)
            data["hosts"] = hosts
            self._write(data)
            return new_host

    def remove_host(self, name: str) -> bool:
        """
        Elimina un host por nombre. Devuelve True si se elimino, False si no existia.
        """
        with self._lock:
            data = self._read()
            hosts = data.get("hosts", [])
            original_len = len(hosts)
            hosts = [h for h in hosts if h["name"].lower() != name.lower()]

            if len(hosts) == original_len:
                return False

            data["hosts"] = hosts
            self._write(data)
            return True

    def update_settings(self, interval: int = None, timeout: int = None) -> dict:
        """Actualiza configuracion global (intervalo, timeout)."""
        with self._lock:
            data = self._read()
            if interval is not None:
                data["check_interval_seconds"] = interval
            if timeout is not None:
                data["timeout_seconds"] = timeout
            self._write(data)
            return {
                "check_interval_seconds": data.get("check_interval_seconds"),
                "timeout_seconds": data.get("timeout_seconds"),
            }
