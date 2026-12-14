"""Capa de base de datos SQL Server (pyodbc), esquema 3FN (WankaAlertaDB) y seguridad SHA-256."""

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


DB_SERVER = os.getenv("DB_SERVER", r"DESKTOP-I8FB8KB\SQLEXPRESS01")
DB_NAME = os.getenv("DB_NAME", "WankaAlertaDB")
DB_DRIVER = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server").strip()
DB_TRUSTED_CONNECTION = _parse_bool(os.getenv("DB_TRUSTED_CONNECTION"), True)
DB_USER = os.getenv("DB_USER", "")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_ENCRYPT = os.getenv("DB_ENCRYPT", "no")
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
    "ODBC Driver 17 for SQL Server",
    "ODBC Driver 18 for SQL Server",
    "SQL Server",
)
_SAFE_DB_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")

# Metadatos visuales para enriquecer /categorias sin romper 3FN en dbo.Categorias
CATEGORY_STYLE_MAP: dict[str, dict[str, str]] = {
    "Baches y Pistas": {"icono": "bi-cone-striped", "color": "#DC2626"},
    "Alumbrado Público": {"icono": "bi-lightbulb", "color": "#D97706"},
    "Residuos y Limpieza": {"icono": "bi-trash3", "color": "#0056D2"},
    "Agua y Desagüe": {"icono": "bi-droplet", "color": "#0EA5E9"},
    "Seguridad Vecinal": {"icono": "bi-shield-exclamation", "color": "#7C3AED"},
}

SEED_CATEGORIAS = [
    ("Baches y Pistas", "Deterioro de calzada, hundimientos, baches y fisuras en pistas o veredas."),
    ("Alumbrado Público", "Postes sin luminaria, focos averiados y fallas de iluminación pública."),
    ("Residuos y Limpieza", "Acumulación de desmonte, residuos sólidos y puntos críticos de limpieza."),
    ("Agua y Desagüe", "Fugas de agua potable, aniegos, buzones sin tapa y colapso de redes."),
    ("Seguridad Vecinal", "Semáforos averiados, señalización dañada y puntos de riesgo ciudadano."),
]

# Contraseña inicial: 123456 (SHA-256: 8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92)
SEED_USUARIOS = [
    ("Carlos Mendoza", "carlos@wankaalerta.pe", "123456"),
    ("Lucía Paredes", "lucia@wankaalerta.pe", "123456"),
    ("Marco Quispe", "marco@wankaalerta.pe", "123456"),
]

SEED_REGISTROS = [
    (
        "Hundimiento y bache profundo en Av. Ferrocarril",
        "Baches y Pistas",
        "Huancayo Centro",
        "Av. Ferrocarril cuadra 8, frente al mercado",
        4800.00,
        -12.067200,
        -75.207800,
        "/assets/incidencia-default.jpg",
        "Activo",
        "carlos@wankaalerta.pe",
        2,
    ),
    (
        "Poste de alumbrado sin luminaria en parque Tupac Amaru",
        "Alumbrado Público",
        "El Tambo",
        "Jr. Nemesio Raez y Parque Túpac Amaru",
        1950.00,
        -12.053800,
        -75.214500,
        "/assets/incidencia-default.jpg",
        "Activo",
        "lucia@wankaalerta.pe",
        6,
    ),
    (
        "Fuga de agua potable y aniego en Av. 9 de Diciembre",
        "Agua y Desagüe",
        "Chilca",
        "Av. 9 de Diciembre cuadra 4",
        3200.00,
        -12.081500,
        -75.203100,
        "/assets/incidencia-default.jpg",
        "Resuelto",
        "carlos@wankaalerta.pe",
        26,
    ),
    (
        "Acumulación de desmonte en cruce hacia Pilcomayo",
        "Residuos y Limpieza",
        "Pilcomayo",
        "Av. Coronel Santivañez altura puente",
        1400.00,
        -12.050400,
        -75.242200,
        "/assets/incidencia-default.jpg",
        "Activo",
        "marco@wankaalerta.pe",
        48,
    ),
    (
        "Semáforo averiado en intersección Calle Real y Breña",
        "Seguridad Vecinal",
        "Huancayo Centro",
        "Calle Real con Jr. Breña",
        2600.00,
        -12.065100,
        -75.204900,
        "/assets/incidencia-default.jpg",
        "Resuelto",
        "lucia@wankaalerta.pe",
        72,
    ),
    (
        "Fisura en vereda escolar I.E. Mariscal Castilla",
        "Baches y Pistas",
        "El Tambo",
        "Av. Mariscal Castilla cuadra 22",
        2100.00,
        -12.047900,
        -75.219800,
        "/assets/incidencia-default.jpg",
        "Activo",
        "carlos@wankaalerta.pe",
        96,
    ),
]


def hash_password(password: str) -> str:
    """Genera el hash SHA-256 hexadecimal de 64 caracteres de la contraseña."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica la contraseña comparando su hash SHA-256 en tiempo constante."""
    candidate = hash_password(password)
    return hmac.compare_digest(candidate, stored_hash.strip().lower())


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
    if "17" in driver or "18" in driver:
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
    """Convierte Decimal y datetime de SQL Server a tipos JSON estándar."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        # GETDATE() devuelve DATETIME local del servidor; adjuntar offset local preserva el cálculo relativo.
        dt = value if value.tzinfo is not None else value.astimezone()
        return dt.isoformat()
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
            IF OBJECT_ID('dbo.Usuarios', 'U') IS NULL
            BEGIN
                CREATE TABLE dbo.Usuarios (
                    id INT IDENTITY(1,1) NOT NULL,
                    nombre VARCHAR(100) NOT NULL,
                    email VARCHAR(120) NOT NULL,
                    password_hash CHAR(64) NOT NULL,
                    fecha_registro DATETIME NOT NULL CONSTRAINT DF_Usuarios_FechaRegistro DEFAULT GETDATE(),
                    CONSTRAINT PK_Usuarios PRIMARY KEY CLUSTERED (id),
                    CONSTRAINT UQ_Usuarios_Email UNIQUE (email),
                    CONSTRAINT CK_Usuarios_PasswordHash CHECK (LEN(password_hash) = 64)
                );
            END
            """
        )
        cursor.execute(
            """
            IF OBJECT_ID('dbo.Categorias', 'U') IS NULL
            BEGIN
                CREATE TABLE dbo.Categorias (
                    id INT IDENTITY(1,1) NOT NULL,
                    nombre VARCHAR(80) NOT NULL,
                    descripcion VARCHAR(255) NULL,
                    CONSTRAINT PK_Categorias PRIMARY KEY CLUSTERED (id),
                    CONSTRAINT UQ_Categorias_Nombre UNIQUE (nombre)
                );
            END
            """
        )
        cursor.execute(
            """
            IF OBJECT_ID('dbo.Registros', 'U') IS NULL
            BEGIN
                CREATE TABLE dbo.Registros (
                    id INT IDENTITY(1,1) NOT NULL,
                    titulo VARCHAR(150) NOT NULL,
                    categoria_id INT NOT NULL,
                    distrito VARCHAR(60) NOT NULL,
                    descripcion VARCHAR(500) NOT NULL,
                    monto DECIMAL(10, 2) NOT NULL,
                    latitud DECIMAL(9, 6) NOT NULL,
                    longitud DECIMAL(9, 6) NOT NULL,
                    imagen_url VARCHAR(300) NULL,
                    estado VARCHAR(20) NOT NULL CONSTRAINT DF_Registros_Estado DEFAULT 'Activo',
                    usuario_id INT NOT NULL,
                    fecha_registro DATETIME NOT NULL CONSTRAINT DF_Registros_FechaRegistro DEFAULT GETDATE(),
                    CONSTRAINT PK_Registros PRIMARY KEY CLUSTERED (id),
                    CONSTRAINT FK_Registros_Categorias FOREIGN KEY (categoria_id) REFERENCES dbo.Categorias(id),
                    CONSTRAINT FK_Registros_Usuarios FOREIGN KEY (usuario_id) REFERENCES dbo.Usuarios(id),
                    CONSTRAINT CK_Registros_Monto CHECK (monto >= 0),
                    CONSTRAINT CK_Registros_Estado CHECK (estado IN ('Activo', 'Resuelto'))
                );

                CREATE NONCLUSTERED INDEX IX_Registros_CategoriaId ON dbo.Registros(categoria_id);
                CREATE NONCLUSTERED INDEX IX_Registros_Distrito ON dbo.Registros(distrito);
                CREATE NONCLUSTERED INDEX IX_Registros_UsuarioId ON dbo.Registros(usuario_id);
                CREATE NONCLUSTERED INDEX IX_Registros_FechaRegistro ON dbo.Registros(fecha_registro DESC);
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
                "INSERT INTO dbo.Categorias (nombre, descripcion) VALUES (?, ?)",
                SEED_CATEGORIAS,
            )

        cursor.execute("SELECT COUNT(*) FROM dbo.Usuarios")
        if int(cursor.fetchone()[0]) == 0:
            user_rows = [
                (nombre, email, hash_password(password))
                for nombre, email, password in SEED_USUARIOS
            ]
            cursor.executemany(
                """
                INSERT INTO dbo.Usuarios (nombre, email, password_hash)
                VALUES (?, ?, ?)
                """,
                user_rows,
            )

        cursor.execute("SELECT COUNT(*) FROM dbo.Registros")
        if int(cursor.fetchone()[0]) == 0:
            cursor.execute("SELECT id, nombre FROM dbo.Categorias")
            cat_map = {str(r.nombre): int(r.id) for r in cursor.fetchall()}

            cursor.execute("SELECT id, email FROM dbo.Usuarios")
            user_map = {str(r.email).lower(): int(r.id) for r in cursor.fetchall()}

            for (
                titulo,
                cat_nombre,
                distrito,
                descripcion,
                monto,
                latitud,
                longitud,
                imagen_url,
                estado,
                usuario_email,
                hours_ago,
            ) in SEED_REGISTROS:
                cursor.execute(
                    """
                    INSERT INTO dbo.Registros (
                        titulo, categoria_id, distrito, descripcion, monto,
                        latitud, longitud, imagen_url, estado, usuario_id, fecha_registro
                    )
                    VALUES (
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, DATEADD(HOUR, ?, GETDATE())
                    )
                    """,
                    (
                        titulo,
                        cat_map[cat_nombre],
                        distrito,
                        descripcion,
                        monto,
                        latitud,
                        longitud,
                        imagen_url,
                        estado,
                        user_map[usuario_email.lower()],
                        -int(hours_ago),
                    ),
                )

        conn.commit()


def init_database() -> None:
    """Inicializa carpeta de uploads, base de datos WankaAlertaDB, tablas 3FN y datos iniciales."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    _ensure_database_exists()
    _ensure_tables_exist()
    _seed_initial_data()
