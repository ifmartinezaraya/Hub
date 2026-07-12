"""
Estado compartido de NetWatch v0.3.

Coordina monitoreo, historial, alertas (consola + Telegram + webhook)
y permite recargar hosts en caliente sin reiniciar.
"""

import json
import threading
import time
from pathlib import Path

from .monitor import check_all, CheckResult
from .storage import Storage
from .alerts import AlertManager, ConsoleAlerter, WebhookAlerter
from .telegram import TelegramAlerter


class MonitorState:
    """Mantiene los ultimos resultados, el historial y las alertas."""

    def __init__(self, config_path: str = "hosts.json", db_path: str = "netwatch.db"):
        self.config_path = Path(config_path)
        self._lock = threading.Lock()
        self._results: list[CheckResult] = []
        self._last_run: str | None = None
        self._stop = threading.Event()

        config = self._load_config()
        self.hosts = config["hosts"]
        self.check_interval = config.get("check_interval_seconds", 10)
        self.timeout = config.get("timeout_seconds", 3)

        # Historial SQLite.
        self.storage = Storage(db_path)

        # Sistema de alertas: consola siempre + opcionales.
        alerters = [ConsoleAlerter()]

        # Telegram (si esta configurado).
        tg_token = config.get("telegram_bot_token")
        tg_chat = config.get("telegram_chat_id")
        if tg_token and tg_chat:
            alerters.append(TelegramAlerter(tg_token, tg_chat))
            print("  [Alertas] Telegram configurado.")

        # Webhook generico (Slack, Discord, etc.)
        webhook_url = config.get("webhook_url")
        if webhook_url:
            alerters.append(WebhookAlerter(webhook_url))
            print("  [Alertas] Webhook configurado.")

        self.alerts = AlertManager(alerters=alerters)

    def _load_config(self) -> dict:
        """Lee la configuracion desde hosts.json."""
        with open(self.config_path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    def reload_hosts(self) -> None:
        """Recarga la lista de hosts desde el archivo (sin reiniciar)."""
        config = self._load_config()
        with self._lock:
            self.hosts = config["hosts"]
            self.check_interval = config.get("check_interval_seconds", 10)
            self.timeout = config.get("timeout_seconds", 3)

    def run_once(self) -> None:
        """Ejecuta un ciclo: chequea hosts, guarda historial y procesa alertas."""
        with self._lock:
            hosts = list(self.hosts)
            timeout = self.timeout

        results = check_all(hosts, timeout=timeout)

        # Guardar en historial.
        self.storage.save_many(results)

        # Procesar alertas.
        self.alerts.process(results)

        # Actualizar estado en memoria.
        with self._lock:
            self._results = results
            self._last_run = time.strftime("%Y-%m-%d %H:%M:%S")

    def start_background(self) -> None:
        """Arranca el hilo de monitoreo periodico."""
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
        """Foto del estado actual para el panel."""
        with self._lock:
            results = [r.to_dict() for r in self._results]

        total = len(results)
        up = sum(1 for r in results if r["status"] == "UP")
        return {
            "last_run": self._last_run,
            "summary": {"total": total, "up": up, "down": total - up},
            "results": results,
            "alerts": self.alerts.recent(limit=10),
        }
