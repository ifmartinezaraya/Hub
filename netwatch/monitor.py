"""
Motor de monitoreo de NetWatch.

Aqui vive la logica que revisa si un host (servidor, sitio web, dispositivo
de red) esta "arriba" (UP) o "caido" (DOWN), y cuanto tarda en responder.

Como estudiante de redes, esta es la parte mas importante para ti:
usamos SOCKETS TCP directamente, que es como se comunican de verdad las
maquinas en una red. No usamos ninguna libreria externa.
"""

import socket
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone


@dataclass
class CheckResult:
    """Representa el resultado de revisar UN host en UN momento dado."""
    name: str
    host: str
    port: int
    status: str            # "UP" (activo) o "DOWN" (caido)
    latency_ms: float | None  # milisegundos que tardo en responder (None si esta caido)
    checked_at: str        # fecha/hora del chequeo en formato ISO
    error: str | None = None  # mensaje de error si algo fallo

    def to_dict(self) -> dict:
        """Convierte el resultado en un diccionario (util para el API JSON)."""
        return asdict(self)


def check_host(name: str, host: str, port: int, timeout: float = 3.0) -> CheckResult:
    """
    Revisa si un host responde en un puerto TCP determinado.

    COMO FUNCIONA (fundamentos de redes):
    1. Creamos un "socket", que es el punto final de una conexion de red.
    2. Intentamos CONECTARNOS al host en el puerto indicado.
       - Si la conexion se establece  -> el servicio esta ACTIVO (UP).
       - Si falla o se agota el tiempo -> el servicio esta CAIDO (DOWN).
    3. Medimos cuanto tarda la conexion = LATENCIA (que tan "lejos"/lento esta).

    Ejemplos de puertos comunes:
      - 80  = HTTP (web sin cifrar)
      - 443 = HTTPS (web cifrada)
      - 53  = DNS (traduccion de nombres a IPs)
      - 22  = SSH (acceso remoto)
    """
    started = time.perf_counter()  # cronometro de alta precision

    try:
        # socket.create_connection intenta resolver el nombre (DNS) y conectar.
        # El "with" garantiza que la conexion se cierre sola al terminar.
        with socket.create_connection((host, port), timeout=timeout):
            elapsed_ms = (time.perf_counter() - started) * 1000
            return CheckResult(
                name=name,
                host=host,
                port=port,
                status="UP",
                latency_ms=round(elapsed_ms, 1),
                checked_at=_now_iso(),
            )

    except socket.timeout:
        # El host no respondio dentro del tiempo limite.
        return CheckResult(
            name=name, host=host, port=port, status="DOWN",
            latency_ms=None, checked_at=_now_iso(),
            error=f"Sin respuesta en {timeout}s (timeout)",
        )

    except socket.gaierror:
        # No se pudo resolver el nombre del host (problema de DNS o nombre malo).
        return CheckResult(
            name=name, host=host, port=port, status="DOWN",
            latency_ms=None, checked_at=_now_iso(),
            error="No se pudo resolver el nombre (DNS)",
        )

    except OSError as exc:
        # Cualquier otro error de red (conexion rechazada, red inalcanzable, etc.)
        return CheckResult(
            name=name, host=host, port=port, status="DOWN",
            latency_ms=None, checked_at=_now_iso(),
            error=str(exc),
        )


def check_all(hosts: list[dict], timeout: float = 3.0) -> list[CheckResult]:
    """Revisa una lista completa de hosts, uno por uno, y devuelve los resultados."""
    results: list[CheckResult] = []
    for item in hosts:
        result = check_host(
            name=item.get("name", item["host"]),
            host=item["host"],
            port=int(item.get("port", 80)),
            timeout=timeout,
        )
        results.append(result)
    return results


def _now_iso() -> str:
    """Devuelve la fecha y hora actual (UTC) en formato ISO 8601."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
