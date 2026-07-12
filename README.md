# NetWatch v0.3 - Monitor de Redes

Monitor de redes que revisa si tus servidores, sitios web o dispositivos estan
**activos (UP)** o **caidos (DOWN)**, mide su **latencia**, calcula el
**% de uptime** y te avisa al instante cuando algo falla.

100% hecho con la **libreria estandar de Python** — zero dependencias externas.

---

## Funcionalidades

- **Monitoreo TCP** con medicion de latencia en tiempo real
- **Historial en SQLite** — % de uptime por host (24h, 7d, 30d)
- **Alertas inteligentes** — solo avisa en CAMBIO de estado (caida/recuperacion)
- **Telegram** — alertas gratis a tu celular al instante
- **Webhook** — compatible con Slack, Discord, o cualquier URL
- **Reportes por email** — reporte HTML de uptime para tus clientes
- **Login y multi-usuario** — modelo SaaS (cada usuario ve sus hosts)
- **Panel web** — dashboard con sparklines, uptime y administracion
- **API JSON** — para integrar con otras herramientas
- **Admin panel** — agregar/quitar hosts desde la web (sin editar archivos)

---

## Como usarlo

```bash
python run.py
```

Abre en tu navegador:
```
http://localhost:8090/login
```

**Credenciales por defecto:**
- Usuario: `admin`
- Contrasena: `admin123`

(Cambia la contrasena en produccion!)

---

## Configurar alertas

### Telegram (gratis)

1. Habla con [@BotFather](https://t.me/BotFather) en Telegram → crea un bot → te da un **TOKEN**
2. Habla con [@userinfobot](https://t.me/userinfobot) → te da tu **CHAT_ID**
3. En `hosts.json` agrega:

```json
{
  "telegram_bot_token": "123456:ABC-DEF...",
  "telegram_chat_id": "987654321"
}
```

### Webhook (Slack, Discord)

```json
{
  "webhook_url": "https://hooks.slack.com/services/T.../B.../xxx"
}
```

### Email (reportes)

```json
{
  "email": {
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "username": "tu@gmail.com",
    "password": "app_password_de_gmail",
    "from": "tu@gmail.com",
    "to": ["cliente@empresa.com"]
  }
}
```

---

## API Endpoints

| Metodo | Ruta | Descripcion |
|--------|------|-------------|
| GET | `/api/status` | Estado actual + alertas recientes |
| GET | `/api/uptime?hours=24` | % de uptime por host |
| GET | `/api/history?name=Host&limit=50` | Historial de un host |
| GET | `/api/hosts` | Lista de hosts configurados |
| POST | `/api/hosts` | Agregar host `{name, host, port}` |
| DELETE | `/api/hosts` | Eliminar host `{name}` |
| POST | `/api/login` | Login `{username, password}` |
| POST | `/api/register` | Registro `{username, password}` |
| POST | `/api/logout` | Cerrar sesion |
| GET | `/api/report` | Reporte HTML de uptime |
| GET | `/api/users` | Listar usuarios (solo admin) |

---

## Estructura del proyecto

```
Hub/
├── run.py                  # Punto de arranque
├── hosts.json              # Configuracion de hosts y alertas
├── netwatch/
│   ├── monitor.py          # Motor: chequeo TCP + latencia (sockets)
│   ├── storage.py          # Base de datos SQLite (historial + uptime)
│   ├── alerts.py           # Sistema de alertas (consola + webhook)
│   ├── telegram.py         # Alertas por Telegram
│   ├── reports.py          # Reportes de uptime por email (HTML)
│   ├── auth.py             # Autenticacion (login, sesiones, multi-usuario)
│   ├── config_manager.py   # CRUD de hosts (agregar/quitar desde el panel)
│   ├── state.py            # Coordinador: monitoreo + storage + alertas
│   └── server.py           # Servidor web + API REST
└── web/
    ├── index.html           # Panel principal (dashboard)
    └── login.html           # Pagina de login/registro
```

---

## Requisitos

- Python 3.10+ (recomendado 3.11)
- Nada mas. Zero `pip install`.

---

## Modelo de negocio (SaaS)

Este proyecto esta disenado para crecer como un servicio de suscripcion:

1. **Plan gratis** — 3 hosts, 1 usuario, alertas por consola
2. **Plan Pro ($5-10 USD/mes)** — hosts ilimitados, Telegram, reportes email
3. **Plan Business ($20-50 USD/mes)** — multi-usuario, webhook, SLA reports

---

## Roadmap

- [x] Monitoreo TCP con latencia
- [x] Historial en SQLite + % uptime
- [x] Alertas por cambio de estado
- [x] Alertas por Telegram
- [x] Reportes de uptime por email
- [x] Login y multi-usuario
- [x] Panel de administracion (CRUD hosts)
- [ ] Graficos de latencia historica (charts)
- [ ] Notificaciones push (PWA)
- [ ] Monitoreo HTTP (verificar contenido, no solo conexion)
- [ ] Deploy con Docker
- [ ] Pagos con Stripe/MercadoPago
