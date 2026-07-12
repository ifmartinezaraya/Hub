"""
Alertas por Telegram para NetWatch.

Envia notificaciones a un chat/grupo de Telegram cuando un host
se cae o se recupera. Usa la API de Telegram Bot (gratuita).

COMO CONFIGURARLO:
1. Habla con @BotFather en Telegram y crea un bot (te da un TOKEN).
2. Obtén tu CHAT_ID (habla con @userinfobot o @getidsbot).
3. Agrega en hosts.json:
   "telegram_bot_token": "TU_TOKEN",
   "telegram_chat_id": "TU_CHAT_ID"

Es GRATIS y llegan las alertas al instante a tu celular.
"""

import json
import urllib.request
import urllib.error


class TelegramAlerter:
    """
    Envia alertas a Telegram usando la API de bots.

    No requiere librerias externas (usa urllib de la libreria estandar).
    """

    TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.url = self.TELEGRAM_API.format(token=bot_token)

    def send(self, event: dict) -> None:
        """
        Envia una alerta formateada a Telegram.

        Usa emojis para que sea facil de leer en el celular:
          - Caida = sirena roja
          - Recuperacion = check verde
        """
        recovered = event.get("recovered", False)

        if recovered:
            emoji = "\\u2705"  # check verde
            title = "RECUPERADO"
        else:
            emoji = "\\U0001F6A8"  # sirena
            title = "CAIDA DETECTADA"

        text = (
            f"{emoji} *{title}*\\n\\n"
            f"*Host:* {event['name']}\\n"
            f"*Direccion:* `{event['host']}:{event['port']}`\\n"
            f"*Cambio:* {event['from']} \\u2192 {event['to']}\\n"
            f"*Hora:* {event['at']}\\n\\n"
            f"_NetWatch Monitor_"
        )

        payload = json.dumps({
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }).encode("utf-8")

        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            urllib.request.urlopen(req, timeout=10)
        except urllib.error.URLError as e:
            # No queremos que un fallo de Telegram tumbe el monitor.
            print(f"  (Telegram fallo: {e})")
