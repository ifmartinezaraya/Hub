"""
Estado compartido de NetWatch.

Guarda en memoria los ultimos resultados de los chequeos, los persiste en la
base de datos (historial) y dispara alertas cuando un host cambia de estado.
Ejecuta el monitoreo en segundo plano (en un hilo aparte) cada cierto intervalo.
"""

import json
import threading
import time
from pathlib import Path

from .monitor import check_all, CheckResult
from .storage import Storage
from .alerts import AlertManager, ConsoleAlerter, WebhookAlerter


class MonitorState:
    """Mantiene los ultimos resultados, el historial y las alertas."""

    def __init__(self, config_path: str = "hosts.json", db_path: str = "netwatch.db"):
        self.config_path = Path(config_path)
        self._lock = threading.Lock()   # evita conflictos entre hilos
        self._results: list[CheckResult] = []
        self._last_run: str | None = None
        self._stop = threading.Event()

        config = self._load_config()
        self.hosts = config["hosts"]
        self.check_interval = config.get("check_interval_seconds", 10)
        self.timeout = config.get("timeout_seconds", 3)

        # Historial en base de datos SQLite.
        self.storage = Storage(db_path)

        # Sistema de alertas: siempre consola, y opcionalmente un webhook
        # si se define "webhook_url" en hosts.json.
        alerters = [ConsoleAlerter()]
        webhook_url = config.get("webhook_url")
        if webhook_url:
            alerters.append(WebhookAlerter(webhook_url))
        self.alerts = AlertManager(alerters=alerters)

    def _load_config(self) -> dict:
        """Lee la lista de hosts y ajustes desde el archivo hosts.json."""
        with open(self.config_path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    def run_once(self) -> None:
        """Ejecuta un ciclo: chequea hosts, guarda historial y procesa alertas."""
        results = check_all(self.hosts, timeout=self.timeout)

        # 1) Guardamos en el historial (base de datos).
        self.storage.save_many(results)

        # 2) Revisamos si hubo cambios de estado -> alertas.
        self.alerts.process(results)

        # 3) Actualizamos el estado en memoria para el panel.
        with self._lock:
            self._results = results
            self._last_run = time.strftime("%Y-%m-%d %H:%M:%S")

    def start_background(self) -> None:
        """Arranca el hilo que revisa los hosts en bucle cada X segundos."""
        def loop():
            while not self._stop.is_set():
                self.run_once()
                self._stop.wait(self.check_interval)

        thread = threading.Thread(target=loop, daemon=True)
        thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.storage.close()

    def snapshot(self) -> dict:
        """Devuelve una foto del estado actual, lista para enviar como JSON."""
        with self._lock:
            results = [r.to_dict() for r in self._results]

        total = len(results)
        up = sum(1 for r in results if r["status"] == "UP")
        return {
            "last_run": self._last_run,
            "summary": {
                "total": total,
                "up": up,
                "down": total - up,
            },
            "results": results,
            "alerts": self.alerts.recent(limit=10),
        }
