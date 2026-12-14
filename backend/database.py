"""Capa de base de datos SQL Server (pyodbc), inicialización 3FN y seguridad SHA-256."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyodbc

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"


def _load_dotenv(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


def _parse_csv(raw: str | None, default: list[str]) -> list[str]:
    if not raw or not raw.strip():
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


DB_SERVER = os.getenv("DB_SERVER", r"localhost\SQLEXPRESS")
DB_NAME = os.getenv("DB_NAME", "WankaAlerta")
DB_DRIVER = os.getenv("DB_DRIVER", "").strip()
DB_TRUSTED_CONNECTION = _parse_bool(os.getenv("DB_TRUSTED_CONNECTION"), True)
DB_USER = os.getenv("DB_USER", "")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_ENCRYPT = os.getenv("DB_ENCRYPT", "yes")
DB_TRUST_SERVER_CERTIFICATE = os.getenv("DB_TRUST_SERVER_CERTIFICATE", "yes")

JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY",
    "wanka-alerta-dev-secret-2026-cambia-en-produccion",
)
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))
CRITICAL_COST_THRESHOLD = float(os.getenv("CRITICAL_COST_THRESHOLD", "4000"))
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

CORS_ORIGINS = _parse_csv(
    os.getenv("CORS_ORIGINS"),
    ["http://localhost:4200", "http://127.0.0.1:4200"],
)

_PREFERRED_DRIVERS = (
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
    "SQL Server",
)
_SAFE_DB_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")

# Categorías sincronizadas exactamente con frontend/src/app/services/api.service.ts
SEED_CATEGORIAS = [
    ("Baches y Pistas", "bi-cone-striped", "#DC2626"),
    ("Alumbrado Público", "bi-lightbulb", "#D97706"),
    ("Residuos y Limpieza", "bi-trash3", "#0056D2"),
    ("Agua y Desagüe", "bi-droplet", "#0EA5E9"),
    ("Seguridad Vecinal", "bi-shield-exclamation", "#7C3AED"),
]

SEED_USUARIOS = [
    ("Carlos Mendoza", "carlos@wankaalerta.pe", "wanka123", "Huancayo Centro"),
    ("Lucía Paredes", "lucia@wankaalerta.pe", "wanka123", "El Tambo"),
    ("Marco Quispe", "marco@wankaalerta.pe", "wanka123", "Pilcomayo"),
]

SEED_INCIDENCIAS = [
    (
        "Hundimiento y bache profundo en Av. Ferrocarril",
        "Av. Ferrocarril cuadra 8, frente al mercado",
        "Huancayo Centro",
        "Baches y Pistas",
        4800.00,
        -12.067200,
        -75.207800,
        "Activo",
        "Crítica",
        "/assets/incidencia-default.jpg",
        "carlos@wankaalerta.pe",
        2,
    ),
    (
        "Poste de alumbrado sin luminaria en parque Tupac Amaru",
        "Jr. Nemesio Raez y Parque Túpac Amaru",
        "El Tambo",
        "Alumbrado Público",
        1950.00,
        -12.053800,
        -75.214500,
        "Activo",
        "Normal",
        "/assets/incidencia-default.jpg",
        "lucia@wankaalerta.pe",
        6,
    ),
    (
        "Fuga de agua potable y aniego en Av. 9 de Diciembre",
        "Av. 9 de Diciembre cuadra 4",
        "Chilca",
        "Agua y Desagüe",
        3200.00,
        -12.081500,
        -75.203100,
        "Resuelto",
        "Normal",
        "/assets/incidencia-default.jpg",
        "carlos@wankaalerta.pe",
        26,
    ),
    (
        "Acumulación de desmonte en cruce hacia Pilcomayo",
        "Av. Coronel Santivañez altura puente",
        "Pilcomayo",
        "Residuos y Limpieza",
        1400.00,
        -12.050400,
        -75.242200,
        "Activo",
        "Normal",
        "/assets/incidencia-default.jpg",
        "marco@wankaalerta.pe",
        48,
    ),
    (
        "Semáforo averiado en intersección Calle Real y Breña",
        "Calle Real con Jr. Breña",
        "Huancayo Centro",
        "Seguridad Vecinal",
        2600.00,
        -12.065100,
        -75.204900,
        "Resuelto",
        "Normal",
        "/assets/incidencia-default.jpg",
        "lucia@wankaalerta.pe",
        72,
    ),
    (
        "Fisura en vereda escolar I.E. Mariscal Castilla",
        "Av. Mariscal Castilla cuadra 22",
        "El Tambo",
        "Baches y Pistas",
        2100.00,
        -12.047900,
        -75.219800,
        "Activo",
        "Normal",
        "/assets/incidencia-default.jpg",
        "carlos@wankaalerta.pe",
        96,
    ),
]


def hash_password(password: str) -> str:
    """Genera el hash SHA-256 hexadecimal de la contraseña."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica la contraseña comparando su hash SHA-256 en tiempo constante."""
    candidate = hash_password(password)
    return hmac.compare_digest(candidate, stored_hash)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def create_access_token(user: dict[str, Any]) -> str:
    """Crea un JWT HS256 firmado con librería estándar."""
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=JWT_EXPIRE_MINUTES)
    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "nombre": user["nombre"],
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    encoded_header = _b64url_encode(
        json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    encoded_payload = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
    signature = hmac.new(
        JWT_SECRET_KEY.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    return f"{encoded_header}.{encoded_payload}.{_b64url_encode(signature)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Valida firma y expiración de un JWT HS256."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Formato de token inválido")

    encoded_header, encoded_payload, encoded_sig = parts
    signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
    expected_sig = hmac.new(
        JWT_SECRET_KEY.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()

    try:
        provided_sig = _b64url_decode(encoded_sig)
        header = json.loads(_b64url_decode(encoded_header).decode("utf-8"))
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Token ilegible") from exc

    if header.get("alg") != JWT_ALGORITHM:
        raise ValueError("Algoritmo inválido")
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise ValueError("Firma inválida")

    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < int(datetime.now(timezone.utc).timestamp()):
        raise ValueError("Token expirado")
    return payload


def resolve_odbc_driver() -> str:
    """Detecta automáticamente el driver ODBC de SQL Server disponible."""
    if DB_DRIVER:
        return f"{{{DB_DRIVER.strip('{}')}}}"
    installed = pyodbc.drivers()
    for preferred in _PREFERRED_DRIVERS:
        if preferred in installed:
            return f"{{{preferred}}}"
    raise RuntimeError(
        f"No se encontró un driver ODBC compatible para SQL Server. Detectados: {installed}"
    )


def build_connection_string(database: str | None = None) -> str:
    """Construye la cadena de conexión ODBC para SQL Server."""
    driver = resolve_odbc_driver()
    target_db = database or DB_NAME
    parts = [
        f"DRIVER={driver}",
        f"SERVER={DB_SERVER}",
        f"DATABASE={target_db}",
    ]
    if DB_TRUSTED_CONNECTION:
        parts.append("Trusted_Connection=yes")
    else:
        parts.append(f"UID={DB_USER}")
        parts.append(f"PWD={DB_PASSWORD}")

    if "18" in driver:
        parts.append(f"Encrypt={DB_ENCRYPT}")
        parts.append(f"TrustServerCertificate={DB_TRUST_SERVER_CERTIFICATE}")
    return ";".join(parts) + ";"


def get_connection(
    *,
    database: str | None = None,
    autocommit: bool = False,
) -> pyodbc.Connection:
    """Abre una conexión pyodbc a SQL Server."""
    return pyodbc.connect(
        build_connection_string(database=database),
        autocommit=autocommit,
        timeout=10,
    )


def get_db() -> Generator[pyodbc.Connection, None, None]:
    """Dependencia FastAPI por petición HTTP."""
    conn = get_connection(autocommit=False)
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def serialize_value(value: Any) -> Any:
    """Convierte Decimal y datetime UTC de SQL Server a tipos JSON estándar."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return value


def row_to_dict(cursor: pyodbc.Cursor, row: pyodbc.Row) -> dict[str, Any]:
    columns = [col[0] for col in cursor.description]
    return {col: serialize_value(val) for col, val in zip(columns, row)}


def rows_to_dicts(cursor: pyodbc.Cursor, rows: list[pyodbc.Row]) -> list[dict[str, Any]]:
    columns = [col[0] for col in cursor.description]
    return [
        {col: serialize_value(val) for col, val in zip(columns, row)}
        for row in rows
    ]


def _ensure_database_exists() -> None:
    if not _SAFE_DB_NAME_RE.match(DB_NAME):
        raise ValueError(f"Nombre de base de datos inválido: {DB_NAME!r}")
    with get_connection(database="master", autocommit=True) as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"""
            IF DB_ID(?) IS NULL
            BEGIN
                CREATE DATABASE [{DB_NAME}];
            END
            """,
            (DB_NAME,),
        )


def _ensure_tables_exist() -> None:
    with get_connection(autocommit=False) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            IF OBJECT_ID('dbo.Categorias', 'U') IS NULL
            BEGIN
                CREATE TABLE dbo.Categorias (
                    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
                    nombre NVARCHAR(100) NOT NULL UNIQUE,
                    icono NVARCHAR(80) NULL,
                    color NVARCHAR(20) NULL
                );
            END
            """
        )
        cursor.execute(
            """
            IF OBJECT_ID('dbo.Usuarios', 'U') IS NULL
            BEGIN
                CREATE TABLE dbo.Usuarios (
                    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
                    nombre NVARCHAR(120) NOT NULL,
                    email NVARCHAR(180) NOT NULL UNIQUE,
                    password_hash NVARCHAR(255) NOT NULL,
                    distrito NVARCHAR(80) NOT NULL CONSTRAINT DF_Usuarios_Distrito DEFAULT N'Huancayo Centro',
                    verificado BIT NOT NULL CONSTRAINT DF_Usuarios_Verificado DEFAULT 1,
                    created_at DATETIME2 NOT NULL CONSTRAINT DF_Usuarios_CreatedAt DEFAULT SYSUTCDATETIME()
                );
            END
            """
        )
        cursor.execute(
            """
            IF OBJECT_ID('dbo.Incidencias', 'U') IS NULL
            BEGIN
                CREATE TABLE dbo.Incidencias (
                    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
                    titulo NVARCHAR(160) NOT NULL,
                    referencia NVARCHAR(255) NOT NULL,
                    distrito NVARCHAR(80) NOT NULL,
                    categoria_id INT NOT NULL,
                    costo_estimado DECIMAL(12, 2) NOT NULL CONSTRAINT DF_Incidencias_Costo DEFAULT 0,
                    latitud DECIMAL(9, 6) NOT NULL,
                    longitud DECIMAL(9, 6) NOT NULL,
                    estado NVARCHAR(20) NOT NULL CONSTRAINT DF_Incidencias_Estado DEFAULT N'Activo',
                    prioridad NVARCHAR(20) NOT NULL CONSTRAINT DF_Incidencias_Prioridad DEFAULT N'Normal',
                    imagen_url NVARCHAR(500) NULL,
                    usuario_id INT NOT NULL,
                    created_at DATETIME2 NOT NULL CONSTRAINT DF_Incidencias_CreatedAt DEFAULT SYSUTCDATETIME(),
                    CONSTRAINT FK_Incidencias_Categorias FOREIGN KEY (categoria_id) REFERENCES dbo.Categorias(id),
                    CONSTRAINT FK_Incidencias_Usuarios FOREIGN KEY (usuario_id) REFERENCES dbo.Usuarios(id),
                    CONSTRAINT CK_Incidencias_Estado CHECK (estado IN (N'Activo', N'Resuelto')),
                    CONSTRAINT CK_Incidencias_Prioridad CHECK (prioridad IN (N'Crítica', N'Normal')),
                    CONSTRAINT CK_Incidencias_Costo CHECK (costo_estimado >= 0)
                );

                CREATE INDEX IX_Incidencias_CategoriaId ON dbo.Incidencias(categoria_id);
                CREATE INDEX IX_Incidencias_Distrito ON dbo.Incidencias(distrito);
                CREATE INDEX IX_Incidencias_UsuarioId ON dbo.Incidencias(usuario_id);
                CREATE INDEX IX_Incidencias_CreatedAt ON dbo.Incidencias(created_at DESC);
            END
            """
        )
        conn.commit()


def _seed_initial_data() -> None:
    with get_connection(autocommit=False) as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM dbo.Categorias")
        if int(cursor.fetchone()[0]) == 0:
            cursor.executemany(
                "INSERT INTO dbo.Categorias (nombre, icono, color) VALUES (?, ?, ?)",
                SEED_CATEGORIAS,
            )

        cursor.execute("SELECT COUNT(*) FROM dbo.Usuarios")
        if int(cursor.fetchone()[0]) == 0:
            user_rows = [
                (nombre, email, hash_password(password), distrito, 1)
                for nombre, email, password, distrito in SEED_USUARIOS
            ]
            cursor.executemany(
                """
                INSERT INTO dbo.Usuarios (nombre, email, password_hash, distrito, verificado)
                VALUES (?, ?, ?, ?, ?)
                """,
                user_rows,
            )
        else:
            # Si existían hashes semilla previos en otro formato, los normalizamos a SHA-256
            for _nombre, email, password, _distrito in SEED_USUARIOS:
                cursor.execute(
                    """
                    UPDATE dbo.Usuarios
                    SET password_hash = ?
                    WHERE LOWER(email) = ? AND password_hash LIKE 'pbkdf2_sha256$%'
                    """,
                    (hash_password(password), email.lower()),
                )

        cursor.execute("SELECT COUNT(*) FROM dbo.Incidencias")
        if int(cursor.fetchone()[0]) == 0:
            cursor.execute("SELECT id, nombre FROM dbo.Categorias")
            cat_map = {str(r.nombre): int(r.id) for r in cursor.fetchall()}

            cursor.execute("SELECT id, email FROM dbo.Usuarios")
            user_map = {str(r.email).lower(): int(r.id) for r in cursor.fetchall()}

            for (
                titulo,
                referencia,
                distrito,
                cat_nombre,
                costo_estimado,
                latitud,
                longitud,
                estado,
                prioridad,
                imagen_url,
                usuario_email,
                hours_ago,
            ) in SEED_INCIDENCIAS:
                cursor.execute(
                    """
                    INSERT INTO dbo.Incidencias (
                        titulo, referencia, distrito, categoria_id, costo_estimado,
                        latitud, longitud, estado, prioridad, imagen_url, usuario_id, created_at
                    )
                    VALUES (
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, DATEADD(HOUR, ?, SYSUTCDATETIME())
                    )
                    """,
                    (
                        titulo,
                        referencia,
                        distrito,
                        cat_map[cat_nombre],
                        costo_estimado,
                        latitud,
                        longitud,
                        estado,
                        prioridad,
                        imagen_url,
                        user_map[usuario_email.lower()],
                        -int(hours_ago),
                    ),
                )

        conn.commit()


def init_database() -> None:
    """Inicializa carpeta de uploads, base de datos SQL Server, tablas 3FN y datos iniciales."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    _ensure_database_exists()
    _ensure_tables_exist()
    _seed_initial_data()
