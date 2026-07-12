"""
Sistema de autenticacion de NetWatch.

Implementa login con usuario/contrasena y sesiones con token.
Cada usuario tiene su propia lista de hosts (modelo multi-tenant/SaaS).

Usa SQLite para guardar usuarios y hashlib para las contrasenas.
No requiere dependencias externas.

COMO FUNCIONA:
1. El usuario se registra o es creado por un admin.
2. Al hacer login, recibe un token de sesion (cookie).
3. Cada request al panel verifica el token.
4. Cada usuario solo ve SUS hosts (aislamiento).
"""

import hashlib
import os
import sqlite3
import threading
import time
from dataclasses import dataclass


@dataclass
class User:
    """Representa un usuario del sistema."""
    id: int
    username: str
    role: str  # "admin" o "user"


class AuthManager:
    """Gestiona usuarios, contrasenas y sesiones."""

    def __init__(self, db_path: str = "netwatch.db"):
        self.db_path = db_path
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._create_tables()
        self._ensure_admin()

    def _create_tables(self) -> None:
        """Crea las tablas de usuarios y sesiones."""
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT    UNIQUE NOT NULL,
                    password TEXT    NOT NULL,
                    salt     TEXT    NOT NULL,
                    role     TEXT    NOT NULL DEFAULT 'user',
                    created  TEXT    NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token    TEXT    PRIMARY KEY,
                    user_id  INTEGER NOT NULL,
                    created  TEXT    NOT NULL DEFAULT (datetime('now')),
                    expires  TEXT    NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS user_hosts (
                    id      INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    name    TEXT    NOT NULL,
                    host    TEXT    NOT NULL,
                    port    INTEGER NOT NULL DEFAULT 80,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );
                """
            )

    def _ensure_admin(self) -> None:
        """Crea un usuario admin por defecto si no existe ninguno."""
        with self._lock:
            row = self._conn.execute(
                "SELECT id FROM users WHERE role = 'admin' LIMIT 1"
            ).fetchone()
            if row is None:
                self._create_user_internal("admin", "admin123", "admin")
                print("  [Auth] Usuario admin creado (user: admin, pass: admin123)")

    def _hash_password(self, password: str, salt: str) -> str:
        """Hashea la contrasena con SHA-256 + salt (nunca guardar texto plano)."""
        return hashlib.sha256((salt + password).encode()).hexdigest()

    def _generate_token(self) -> str:
        """Genera un token aleatorio de 32 bytes (64 chars hex)."""
        return os.urandom(32).hex()

    def _create_user_internal(self, username: str, password: str, role: str) -> int:
        """Crea un usuario (uso interno, sin lock)."""
        salt = os.urandom(16).hex()
        hashed = self._hash_password(password, salt)
        cursor = self._conn.execute(
            "INSERT INTO users (username, password, salt, role) VALUES (?, ?, ?, ?)",
            (username, hashed, salt, role),
        )
        self._conn.commit()
        return cursor.lastrowid

    def register(self, username: str, password: str, role: str = "user") -> User | None:
        """
        Registra un nuevo usuario.
        Devuelve el User creado, o None si el username ya existe.
        """
        if len(username) < 3 or len(password) < 4:
            return None
        with self._lock:
            try:
                uid = self._create_user_internal(username, password, role)
                return User(id=uid, username=username, role=role)
            except sqlite3.IntegrityError:
                return None  # username duplicado

    def login(self, username: str, password: str) -> str | None:
        """
        Verifica credenciales y devuelve un token de sesion.
        Devuelve None si las credenciales son invalidas.
        """
        with self._lock:
            row = self._conn.execute(
                "SELECT id, username, password, salt, role FROM users WHERE username = ?",
                (username,),
            ).fetchone()

        if row is None:
            return None

        hashed = self._hash_password(password, row["salt"])
        if hashed != row["password"]:
            return None

        # Crear sesion (expira en 24 horas)
        token = self._generate_token()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO sessions (token, user_id, expires) "
                "VALUES (?, ?, datetime('now', '+24 hours'))",
                (token, row["id"]),
            )
        return token

    def verify_session(self, token: str) -> User | None:
        """
        Verifica un token de sesion.
        Devuelve el User si es valido y no ha expirado, None en caso contrario.
        """
        if not token:
            return None
        with self._lock:
            row = self._conn.execute(
                """
                SELECT u.id, u.username, u.role
                FROM sessions s JOIN users u ON s.user_id = u.id
                WHERE s.token = ? AND s.expires > datetime('now')
                """,
                (token,),
            ).fetchone()
        if row is None:
            return None
        return User(id=row["id"], username=row["username"], role=row["role"])

    def logout(self, token: str) -> None:
        """Elimina una sesion (logout)."""
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM sessions WHERE token = ?", (token,))

    def list_users(self) -> list[dict]:
        """Lista todos los usuarios (para el admin)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, username, role, created FROM users ORDER BY id"
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Hosts por usuario (multi-tenant) ---

    def get_user_hosts(self, user_id: int) -> list[dict]:
        """Devuelve los hosts de un usuario especifico."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT name, host, port FROM user_hosts WHERE user_id = ? ORDER BY name",
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_user_host(self, user_id: int, name: str, host: str, port: int) -> dict:
        """Agrega un host a un usuario."""
        entry = {"name": name, "host": host, "port": port}
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO user_hosts (user_id, name, host, port) VALUES (?, ?, ?, ?)",
                (user_id, name, host, port),
            )
        return entry

    def remove_user_host(self, user_id: int, name: str) -> bool:
        """Elimina un host de un usuario."""
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM user_hosts WHERE user_id = ? AND name = ?",
                (user_id, name),
            )
        return cursor.rowcount > 0
