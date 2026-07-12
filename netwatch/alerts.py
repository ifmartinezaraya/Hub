"""
Sistema de alertas de NetWatch.

Detecta CAMBIOS de estado (un host que estaba UP se cae, o uno caido se recupera)
y dispara notificaciones. Esta es la funcion "estrella" comercial: avisar al
instante cuando algo falla es justamente por lo que las empresas pagan.

Incluye dos formas de notificar:
  1. ConsoleAlerter  -> imprime la alerta en consola (siempre funciona).
  2. WebhookAlerter  -> envia la alerta a una URL (Slack, Discord, Telegram, etc.).

El envio por webhook usa urllib (libreria estandar), sin dependencias externas.
"""

import json
import urllib.request
from datetime import datetime


class AlertManager:
    """
    Recuerda el ultimo estado conocido de cada host y, cuando cambia,
    notifica a traves de los "alerters" configurados.
    """

    def __init__(self, alerters=None):
        self._last_status: dict[str, str] = {}   # nombre_host -> "UP"/"DOWN"
        self._alerters = alerters or [ConsoleAlerter()]
        self.events: list[dict] = []             # historial de alertas en memoria

    def process(self, results) -> None:
        """Revisa los resultados y dispara alertas si hubo cambios de estado."""
        for r in results:
            previous = self._last_status.get(r.name)
            current = r.status

            # Solo alertamos si YA conociamos el host y su estado CAMBIO.
            if previous is not None and previous != current:
                self._fire(r, previous, current)

            self._last_status[r.name] = current

    def _fire(self, result, previous: str, current: str) -> None:
        """Construye el mensaje de alerta y lo envia por todos los canales."""
        recovered = current == "UP"
        icon = "[OK]" if recovered else "[ALERTA]"
        verb = "se RECUPERO" if recovered else "se CAYO"

        message = (
            f"{icon} {result.name} ({result.host}:{result.port}) {verb} "
            f"-> {current}"
        )
        event = {
            "name": result.name,
            "host": result.host,
            "port": result.port,
            "from": previous,
            "to": current,
            "recovered": recovered,
            "message": message,
            "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.events.append(event)
        # Guardamos solo las ultimas 100 alertas en memoria.
        self.events = self.events[-100:]

        for alerter in self._alerters:
            try:
                alerter.send(event)
            except Exception as exc:  # una alerta que falla no debe tumbar el monitor
                print(f"  (fallo un canal de alerta: {exc})")

    def recent(self, limit: int = 20) -> list[dict]:
        """Devuelve las alertas mas recientes (para mostrarlas en el panel)."""
        return list(reversed(self.events[-limit:]))


class ConsoleAlerter:
    """Muestra la alerta en la consola. Simple y siempre disponible."""

    def send(self, event: dict) -> None:
        print(f"  >> {event['at']}  {event['message']}")


class WebhookAlerter:
    """
    Envia la alerta como JSON a una URL (webhook).

    Compatible con Slack, Discord, Telegram (via bots) o cualquier servicio
    que reciba un POST con JSON. Solo tienes que darle la URL.
    """

    def __init__(self, url: str, timeout: float = 5.0):
        self.url = url
        self.timeout = timeout

    def send(self, event: dict) -> None:
        payload = json.dumps({"text": event["message"], "event": event}).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=self.timeout)
