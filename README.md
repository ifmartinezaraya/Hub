# NetWatch 🛰️

Monitor de redes simple que revisa si tus servidores, sitios web o dispositivos
de red están **activos (UP)** o **caídos (DOWN)**, mide su **latencia** y muestra
todo en un panel web que se actualiza solo.

Hecho 100% con la **librería estándar de Python** — no necesitas instalar nada.

---

## 🚀 Cómo usarlo

```bash
python run.py
```

Luego abre en tu navegador:

```
http://localhost:8090
```

Para detenerlo: `Ctrl + C`.

---

## ⚙️ Configurar qué monitorear

Edita el archivo `hosts.json`. Cada host tiene un nombre, una dirección y un puerto:

```json
{
  "check_interval_seconds": 10,
  "timeout_seconds": 3,
  "hosts": [
    { "name": "Mi sitio web", "host": "misitio.com", "port": 443 },
    { "name": "Mi router",    "host": "192.168.1.1", "port": 80 }
  ]
}
```

Puertos comunes:

| Puerto | Servicio |
|--------|----------|
| 80     | HTTP (web) |
| 443    | HTTPS (web cifrada) |
| 53     | DNS |
| 22     | SSH |
| 3306   | MySQL |

---

## 🧩 Estructura del proyecto

```
netwatch/
├── run.py              # Punto de arranque (ejecuta esto)
├── hosts.json          # Lista de hosts a monitorear (edítalo tú)
├── netwatch/
│   ├── monitor.py      # Motor: chequeo de conexión TCP y latencia (sockets)
│   ├── state.py        # Estado en memoria + monitoreo periódico en 2do plano
│   └── server.py       # Servidor web + API JSON (http.server)
└── web/
    └── index.html      # Panel web (dashboard)
```

---

## 🔌 API

`GET /api/status` → devuelve el estado actual en formato JSON.
Útil para integrar con otras herramientas o crear alertas.

---

## 🗺️ Próximas mejoras (ideas)

- [ ] Guardar historial y mostrar gráficos de disponibilidad
- [ ] Enviar alertas (correo / Telegram) cuando un host se cae
- [ ] Calcular % de uptime por día/semana
- [ ] Login y múltiples usuarios (para el modelo SaaS)
- [ ] Panel para agregar/quitar hosts sin editar el JSON
```
