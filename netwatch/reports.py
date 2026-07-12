"""
Reportes de uptime por email para NetWatch.

Genera un reporte HTML con el % de disponibilidad de cada host
y lo envia por correo. Ideal para enviar reportes diarios/semanales
a tus clientes.

USA smtplib (libreria estandar de Python) - no requiere dependencias.

COMO CONFIGURAR:
Agrega en hosts.json:
  "email": {
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "username": "tu_correo@gmail.com",
    "password": "tu_app_password",
    "from": "tu_correo@gmail.com",
    "to": ["cliente@empresa.com"]
  }

Para Gmail: usa una "App Password" (no tu clave normal).
Busca en Google: "Gmail app password" para crearla.
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime


class ReportGenerator:
    """Genera y envia reportes de uptime por email."""

    def __init__(self, email_config: dict):
        self.smtp_host = email_config.get("smtp_host", "smtp.gmail.com")
        self.smtp_port = email_config.get("smtp_port", 587)
        self.username = email_config.get("username", "")
        self.password = email_config.get("password", "")
        self.from_addr = email_config.get("from", self.username)
        self.to_addrs = email_config.get("to", [])

    def generate_html(self, uptime_data: list[dict], hours: int = 24) -> str:
        """Genera el HTML del reporte de uptime."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        period = f"ultimas {hours} horas"

        rows = ""
        for host in uptime_data:
            pct = host["uptime_pct"]
            if pct >= 99:
                color = "#22c55e"
                status_text = "Excelente"
            elif pct >= 95:
                color = "#f59e0b"
                status_text = "Aceptable"
            else:
                color = "#ef4444"
                status_text = "Critico"

            lat = f"{host['avg_latency_ms']} ms" if host['avg_latency_ms'] else "N/A"

            rows += f"""
            <tr>
              <td style="padding:10px;border-bottom:1px solid #334155;">{host['name']}</td>
              <td style="padding:10px;border-bottom:1px solid #334155;"><code>{host['host']}:{host['port']}</code></td>
              <td style="padding:10px;border-bottom:1px solid #334155;font-weight:bold;color:{color};">{pct}%</td>
              <td style="padding:10px;border-bottom:1px solid #334155;">{lat}</td>
              <td style="padding:10px;border-bottom:1px solid #334155;color:{color};">{status_text}</td>
              <td style="padding:10px;border-bottom:1px solid #334155;">{host['checks']} chequeos</td>
            </tr>
            """

        html = f"""
        <!DOCTYPE html>
        <html>
        <head><meta charset="UTF-8"></head>
        <body style="font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;padding:24px;">
          <div style="max-width:700px;margin:0 auto;background:#1e293b;border-radius:12px;padding:24px;border:1px solid #334155;">
            <h1 style="color:#38bdf8;margin:0 0 8px;">NetWatch - Reporte de Uptime</h1>
            <p style="color:#94a3b8;margin:0 0 24px;">Periodo: {period} | Generado: {now}</p>

            <table style="width:100%;border-collapse:collapse;font-size:14px;">
              <thead>
                <tr style="background:#0f172a;">
                  <th style="padding:10px;text-align:left;">Host</th>
                  <th style="padding:10px;text-align:left;">Direccion</th>
                  <th style="padding:10px;text-align:left;">Uptime</th>
                  <th style="padding:10px;text-align:left;">Latencia prom.</th>
                  <th style="padding:10px;text-align:left;">Estado</th>
                  <th style="padding:10px;text-align:left;">Mediciones</th>
                </tr>
              </thead>
              <tbody>
                {rows}
              </tbody>
            </table>

            <p style="color:#94a3b8;font-size:12px;margin:24px 0 0;text-align:center;">
              Generado automaticamente por NetWatch v0.3
            </p>
          </div>
        </body>
        </html>
        """
        return html

    def send_report(self, uptime_data: list[dict], hours: int = 24) -> bool:
        """
        Genera y envia el reporte por email.
        Devuelve True si se envio correctamente, False si fallo.
        """
        if not self.to_addrs or not self.username:
            print("  (Email no configurado, reporte no enviado)")
            return False

        html = self.generate_html(uptime_data, hours)

        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"NetWatch - Reporte de Uptime ({datetime.now().strftime('%Y-%m-%d')})"
        msg["From"] = self.from_addr
        msg["To"] = ", ".join(self.to_addrs)

        # Version texto plano (fallback)
        text_lines = ["NetWatch - Reporte de Uptime", f"Periodo: ultimas {hours} horas", ""]
        for host in uptime_data:
            text_lines.append(f"  {host['name']}: {host['uptime_pct']}% uptime")
        text = "\\n".join(text_lines)

        msg.attach(MIMEText(text, "plain"))
        msg.attach(MIMEText(html, "html"))

        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=15) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.sendmail(self.from_addr, self.to_addrs, msg.as_string())
            print("  Reporte enviado por email correctamente.")
            return True
        except Exception as e:
            print(f"  (Error enviando email: {e})")
            return False
