"""
Almacenamiento de historial de NetWatch.

Guarda cada resultado de chequeo en una base de datos SQLite. Esto nos permite:
  - Ver el historial de un host (cuando estuvo caido).
  - Calcular el % de uptime (disponibilidad) en un periodo.

SQLite viene incluido en Python (modulo sqlite3), no requiere instalar nada.
Es una base de datos real que guarda todo en UN solo archivo (netwatch.db).
"""

import sqlite3
import threading
from pathlib import Path

from .monitor import CheckResult


class Storage:
    """Maneja la base de datos SQLite donde se guarda el historial de chequeos."""

    def __init__(self, db_path: str = "netwatch.db"):
        self.db_path = str(Path(db_path))
        # check_same_thread=False: permitimos usar la conexion desde el hilo de monitoreo.
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row  # para acceder a columnas por nombre
        self._lock = threading.Lock()
        self._create_tables()

    def _create_tables(self) -> None:
        """Crea la tabla de historial si aun no existe."""
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS checks (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    name       TEXT    NOT NULL,
                    host       TEXT    NOT NULL,
                    port       INTEGER NOT NULL,
                    status     TEXT    NOT NULL,
                    latency_ms REAL,
                    checked_at TEXT    NOT NULL
                )
                """
            )
            # Un indice acelera las consultas por host y fecha.
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_checks_name_time "
                "ON checks (name, checked_at)"
            )

    def save(self, result: CheckResult) -> None:
        """Guarda UN resultado de chequeo en la base de datos."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO checks (name, host, port, status, latency_ms, checked_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (result.name, result.host, result.port,
                 result.status, result.latency_ms, result.checked_at),
            )

    def save_many(self, results: list[CheckResult]) -> None:
        """Guarda varios resultados de una sola vez (mas eficiente)."""
        for r in results:
            self.save(r)

    def uptime(self, hours: int = 24) -> list[dict]:
        """
        Calcula el % de uptime de cada host en las ultimas N horas.

        Uptime = (chequeos con estado UP / total de chequeos) * 100.
        Es la metrica estrella de cualquier servicio de monitoreo.
        """
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT
                    name,
                    host,
                    port,
                    COUNT(*)                                   AS total,
                    SUM(CASE WHEN status = 'UP' THEN 1 ELSE 0 END) AS ups,
                    AVG(CASE WHEN status = 'UP' THEN latency_ms END) AS avg_latency
                FROM checks
                WHERE checked_at >= datetime('now', ?)
                GROUP BY name, host, port
                ORDER BY name
                """,
                (f"-{hours} hours",),
            ).fetchall()

        result = []
        for row in rows:
            total = row["total"] or 0
            ups = row["ups"] or 0
            pct = round((ups / total) * 100, 2) if total else 0.0
            avg_lat = round(row["avg_latency"], 1) if row["avg_latency"] is not None else None
            result.append({
                "name": row["name"],
                "host": row["host"],
                "port": row["port"],
                "checks": total,
                "uptime_pct": pct,
                "avg_latency_ms": avg_lat,
            })
        return result

    def history(self, name: str, limit: int = 50) -> list[dict]:
        """Devuelve los ultimos N chequeos de un host (para graficar su latencia)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT status, latency_ms, checked_at FROM checks "
                "WHERE name = ? ORDER BY id DESC LIMIT ?",
                (name, limit),
            ).fetchall()
        # Los devolvemos en orden cronologico (del mas antiguo al mas nuevo).
        return [dict(r) for r in reversed(rows)]

    def close(self) -> None:
        self._conn.close()
