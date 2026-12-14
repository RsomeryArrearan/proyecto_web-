"""API RESTful de WankaAlerta construida con FastAPI, Uvicorn y pyodbc (SQL Server)."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any

import pyodbc
from fastapi import Depends, FastAPI, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.datastructures import UploadFile as StarletteUploadFile

from database import (
    CORS_ORIGINS,
    CRITICAL_COST_THRESHOLD,
    DB_NAME,
    DB_SERVER,
    MAX_UPLOAD_BYTES,
    UPLOAD_DIR,
    create_access_token,
    decode_access_token,
    get_db,
    hash_password,
    init_database,
    row_to_dict,
    rows_to_dicts,
    verify_password,
)
from schemas import (
    AuthResponse,
    CategoriaOut,
    EstadoUpdateRequest,
    IncidenciaOut,
    IncidenciaPayload,
    LoginRequest,
    RegisterRequest,
    UsuarioOut,
)

_DEFAULT_IMAGE_URL = "/assets/incidencia-default.jpg"
_ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/jpg"}
_bearer_scheme = HTTPBearer(auto_error=False)

_INCIDENCIA_SELECT = """
SELECT
    i.id,
    i.titulo,
    i.referencia,
    i.referencia AS descripcion,
    i.distrito,
    i.categoria_id,
    c.nombre AS categoria_nombre,
    i.costo_estimado,
    i.costo_estimado AS monto,
    i.latitud,
    i.longitud,
    i.estado,
    i.prioridad,
    COALESCE(NULLIF(LTRIM(RTRIM(i.imagen_url)), N''), N'/assets/incidencia-default.jpg') AS imagen_url,
    i.usuario_id,
    u.nombre AS usuario_nombre,
    u.email AS usuario_email,
    i.created_at,
    i.created_at AS fecha_registro
FROM dbo.Incidencias i
INNER JOIN dbo.Categorias c ON c.id = i.categoria_id
INNER JOIN dbo.Usuarios u ON u.id = i.usuario_id
"""


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa carpeta de uploads, base de datos SQL Server, tablas 3FN y seed."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    init_database()
    yield


app = FastAPI(
    title="WankaAlerta API",
    version="1.0.0",
    description=(
        "Backend REST de WankaAlerta para el reporte y monitoreo ciudadano de incidencias "
        "en Huancayo y el Valle del Mantaro (FastAPI + Uvicorn + pyodbc + SQL Server)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")


# ---------------------------------------------------------------------------
# Helpers de autenticación, validaciones e imágenes
# ---------------------------------------------------------------------------


def _fetch_user_by_id(conn: pyodbc.Connection, user_id: int) -> dict[str, Any] | None:
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, nombre, email, distrito, verificado
        FROM dbo.Usuarios
        WHERE id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    if row is None:
        return None
    return {
        "id": int(row.id),
        "nombre": str(row.nombre),
        "email": str(row.email),
        "distrito": str(row.distrito),
        "verificado": bool(row.verificado),
    }


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    conn: pyodbc.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Valida el Bearer JWT de forma estricta."""
    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sesión inválida o expirada. Inicia sesión nuevamente.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise auth_error
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (ValueError, KeyError, TypeError) as exc:
        raise auth_error from exc

    user = _fetch_user_by_id(conn, user_id)
    if user is None:
        raise auth_error
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    conn: pyodbc.Connection = Depends(get_db),
) -> dict[str, Any] | None:
    """Si llega un Bearer token, lo valida; si no llega, retorna None."""
    if credentials is None:
        return None
    return get_current_user(credentials=credentials, conn=conn)


def _format_incidencia(row: dict[str, Any], request: Request) -> IncidenciaOut:
    raw_img = str(row.get("imagen_url") or _DEFAULT_IMAGE_URL)
    if raw_img.startswith("uploads/"):
        base_url = str(request.base_url).rstrip("/")
        row["imagen_url"] = f"{base_url}/{raw_img}"
    else:
        row["imagen_url"] = raw_img
    return IncidenciaOut(**row)


def _fetch_incidencia_by_id(conn: pyodbc.Connection, item_id: int) -> dict[str, Any] | None:
    cursor = conn.cursor()
    cursor.execute(f"{_INCIDENCIA_SELECT} WHERE i.id = ?", (item_id,))
    row = cursor.fetchone()
    if row is None:
        return None
    return row_to_dict(cursor, row)


def _ensure_categoria_exists(conn: pyodbc.Connection, categoria_id: int) -> None:
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM dbo.Categorias WHERE id = ?", (categoria_id,))
    if cursor.fetchone() is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"La categoría con id={categoria_id} no existe.",
        )


def _resolve_prioridad(costo_estimado: float, explicit: str | None) -> str:
    if explicit in {"Crítica", "Normal"}:
        return explicit
    return "Crítica" if costo_estimado >= CRITICAL_COST_THRESHOLD else "Normal"


def _detect_image_extension(content: bytes, content_type: str | None) -> str:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content_type and content_type.lower() in _ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo no corresponde a una imagen PNG o JPEG válida.",
        )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Solo se permiten imágenes PNG o JPEG.",
    )


async def _save_uploaded_image(upload: UploadFile | StarletteUploadFile) -> str:
    content_type = (upload.content_type or "").lower()
    if content_type and content_type not in _ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Solo se permiten imágenes PNG o JPEG.",
        )

    content = await upload.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La imagen subida está vacía.",
        )
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="La imagen supera el tamaño máximo permitido (10 MB).",
        )

    ext = _detect_image_extension(content, content_type)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = (UPLOAD_DIR / filename).resolve()
    dest.write_bytes(content)
    return f"uploads/{filename}"


def _delete_local_upload(stored_imagen_url: str | None) -> None:
    if not stored_imagen_url or not stored_imagen_url.startswith("uploads/"):
        return
    filename = stored_imagen_url.removeprefix("uploads/")
    if not filename or "/" in filename or "\\" in filename:
        return
    upload_root = UPLOAD_DIR.resolve()
    target = (upload_root / filename).resolve()
    if target.parent == upload_root and target.is_file():
        target.unlink(missing_ok=True)


def _format_validation_error(exc: ValidationError) -> HTTPException:
    first = exc.errors()[0] if exc.errors() else {}
    msg = first.get("msg", "Datos inválidos.")
    loc = ".".join(str(part) for part in first.get("loc", ()))
    detail = f"{loc}: {msg}" if loc else str(msg)
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=detail,
    )


async def _parse_incidencia_request(
    request: Request,
) -> tuple[IncidenciaPayload, UploadFile | StarletteUploadFile | None]:
    """Parsea peticiones multipart/form-data o application/json con validación Pydantic."""
    content_type = request.headers.get("content-type", "").lower()
    uploaded_file: UploadFile | StarletteUploadFile | None = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_payload: dict[str, Any] = {
            "titulo": form.get("titulo"),
            "categoria_id": form.get("categoria_id"),
            "distrito": form.get("distrito"),
            "referencia": form.get("referencia") or None,
            "descripcion": form.get("descripcion") or None,
            "costo_estimado": form.get("costo_estimado") if form.get("costo_estimado") not in (None, "") else None,
            "monto": form.get("monto") if form.get("monto") not in (None, "") else None,
            "latitud": form.get("latitud"),
            "longitud": form.get("longitud"),
            "prioridad": form.get("prioridad") or None,
            "estado": form.get("estado") or None,
            "usuario_id": form.get("usuario_id") or None,
        }
        maybe_file = form.get("imagen")
        if isinstance(maybe_file, (UploadFile, StarletteUploadFile)) and maybe_file.filename:
            uploaded_file = maybe_file
    else:
        try:
            raw_payload = await request.json()
            if not isinstance(raw_payload, dict):
                raise ValueError("El JSON debe ser un objeto.")
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cuerpo JSON inválido.",
            ) from exc

    try:
        validated = IncidenciaPayload(**raw_payload)
    except ValidationError as exc:
        raise _format_validation_error(exc) from exc

    return validated, uploaded_file


# ---------------------------------------------------------------------------
# Endpoints de Salud
# ---------------------------------------------------------------------------


@app.get("/", tags=["Salud"])
def root() -> dict[str, str]:
    return {
        "service": "WankaAlerta API",
        "version": "1.0.0",
        "status": "ok",
        "docs": "/docs",
    }


@app.get("/health", tags=["Salud"])
def health_check(conn: pyodbc.Connection = Depends(get_db)) -> dict[str, Any]:
    cursor = conn.cursor()
    cursor.execute("SELECT 1")
    cursor.fetchone()
    return {
        "status": "healthy",
        "database": DB_NAME,
        "server": DB_SERVER,
    }


# ---------------------------------------------------------------------------
# Endpoints de Autenticación (/register, /login, /me)
# ---------------------------------------------------------------------------


@app.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Autenticación"],
    summary="Registrar un nuevo vecino en WankaAlerta",
)
def register_user(
    payload: RegisterRequest,
    conn: pyodbc.Connection = Depends(get_db),
) -> AuthResponse:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM dbo.Usuarios WHERE LOWER(email) = ?",
        (payload.email,),
    )
    if cursor.fetchone() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo electrónico ya está registrado.",
        )

    password_hash = hash_password(payload.password)
    cursor.execute(
        """
        INSERT INTO dbo.Usuarios (nombre, email, password_hash, distrito, verificado)
        OUTPUT INSERTED.id, INSERTED.nombre, INSERTED.email, INSERTED.distrito, INSERTED.verificado
        VALUES (?, ?, ?, ?, 1)
        """,
        (payload.nombre, payload.email, password_hash, payload.distrito),
    )
    row = cursor.fetchone()
    conn.commit()

    user_data = {
        "id": int(row.id),
        "nombre": str(row.nombre),
        "email": str(row.email),
        "distrito": str(row.distrito),
        "verificado": bool(row.verificado),
    }
    token = create_access_token(user_data)

    return AuthResponse(
        **user_data,
        access_token=token,
        token_type="bearer",
        user=UsuarioOut(**user_data),
    )


@app.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    tags=["Autenticación"],
    summary="Iniciar sesión con correo y contraseña",
)
def login_user(
    payload: LoginRequest,
    conn: pyodbc.Connection = Depends(get_db),
) -> AuthResponse:
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, nombre, email, password_hash, distrito, verificado
        FROM dbo.Usuarios
        WHERE LOWER(email) = ?
        """,
        (payload.email,),
    )
    row = cursor.fetchone()

    if row is None or not verify_password(payload.password, str(row.password_hash)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo electrónico o contraseña incorrectos.",
        )

    user_data = {
        "id": int(row.id),
        "nombre": str(row.nombre),
        "email": str(row.email),
        "distrito": str(row.distrito),
        "verificado": bool(row.verificado),
    }
    token = create_access_token(user_data)

    return AuthResponse(
        **user_data,
        access_token=token,
        token_type="bearer",
        user=UsuarioOut(**user_data),
    )


@app.get(
    "/me",
    response_model=UsuarioOut,
    tags=["Autenticación"],
    summary="Obtener perfil del vecino autenticado",
)
def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UsuarioOut:
    return UsuarioOut(**current_user)


# ---------------------------------------------------------------------------
# Endpoints de Categorías (/categorias)
# ---------------------------------------------------------------------------


@app.get(
    "/categorias",
    response_model=list[CategoriaOut],
    tags=["Categorías"],
    summary="Listar categorías de incidencias",
)
def list_categorias(conn: pyodbc.Connection = Depends(get_db)) -> list[CategoriaOut]:
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, nombre, icono, color
        FROM dbo.Categorias
        ORDER BY id ASC
        """
    )
    rows = rows_to_dicts(cursor, cursor.fetchall())
    return [CategoriaOut(**row) for row in rows]


# ---------------------------------------------------------------------------
# Endpoints de Incidencias (/items)
# ---------------------------------------------------------------------------


@app.get(
    "/items",
    response_model=list[IncidenciaOut],
    tags=["Incidencias"],
    summary="Listar incidencias vecinales con filtros opcionales",
)
def list_items(
    request: Request,
    categoria_id: int | None = Query(default=None, gt=0),
    distrito: str | None = Query(default=None),
    usuario_id: int | None = Query(default=None, gt=0),
    estado: str | None = Query(default=None),
    q: str | None = Query(default=None),
    conn: pyodbc.Connection = Depends(get_db),
) -> list[IncidenciaOut]:
    conditions: list[str] = []
    params: list[Any] = []

    if categoria_id is not None:
        conditions.append("i.categoria_id = ?")
        params.append(categoria_id)

    if distrito and distrito.strip() and distrito.strip().lower() != "all":
        conditions.append("i.distrito = ?")
        params.append(distrito.strip())

    if usuario_id is not None:
        conditions.append("i.usuario_id = ?")
        params.append(usuario_id)

    if estado and estado.strip() and estado.strip().lower() != "all":
        conditions.append("LOWER(i.estado) = ?")
        params.append(estado.strip().lower())

    if q and q.strip():
        like_term = f"%{q.strip()}%"
        conditions.append("(i.titulo LIKE ? OR i.referencia LIKE ?)")
        params.extend([like_term, like_term])

    where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"{_INCIDENCIA_SELECT}{where_clause} ORDER BY i.created_at DESC, i.id DESC"

    cursor = conn.cursor()
    cursor.execute(sql, params)
    rows = rows_to_dicts(cursor, cursor.fetchall())
    return [_format_incidencia(row, request) for row in rows]


@app.get(
    "/items/{item_id}",
    response_model=IncidenciaOut,
    tags=["Incidencias"],
    summary="Obtener detalle de una incidencia por ID",
)
def get_item(
    item_id: int,
    request: Request,
    conn: pyodbc.Connection = Depends(get_db),
) -> IncidenciaOut:
    row = _fetch_incidencia_by_id(conn, item_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incidencia no encontrada.",
        )
    return _format_incidencia(row, request)


@app.post(
    "/items",
    response_model=IncidenciaOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Incidencias"],
    summary="Crear incidencia vecinal (multipart/form-data o JSON)",
)
async def create_item(
    request: Request,
    current_user: dict[str, Any] | None = Depends(get_optional_user),
    conn: pyodbc.Connection = Depends(get_db),
) -> IncidenciaOut:
    validated, uploaded_file = await _parse_incidencia_request(request)

    if current_user is not None:
        owner_id = current_user["id"]
    elif validated.usuario_id is not None:
        if _fetch_user_by_id(conn, validated.usuario_id) is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El usuario con id={validated.usuario_id} no existe.",
            )
        owner_id = validated.usuario_id
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Debes iniciar sesión o indicar un usuario_id válido para reportar.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    _ensure_categoria_exists(conn, validated.categoria_id)

    stored_image_path = _DEFAULT_IMAGE_URL
    if uploaded_file is not None:
        stored_image_path = await _save_uploaded_image(uploaded_file)

    final_cost = float(validated.costo_estimado or 0.0)
    final_prioridad = _resolve_prioridad(final_cost, validated.prioridad)

    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO dbo.Incidencias (
                titulo, referencia, distrito, categoria_id, costo_estimado,
                latitud, longitud, estado, prioridad, imagen_url, usuario_id
            )
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?, N'Activo', ?, ?, ?)
            """,
            (
                validated.titulo,
                validated.referencia,
                validated.distrito,
                validated.categoria_id,
                round(final_cost, 2),
                round(validated.latitud, 6),
                round(validated.longitud, 6),
                final_prioridad,
                stored_image_path,
                owner_id,
            ),
        )
        new_id = int(cursor.fetchone()[0])
        conn.commit()
    except Exception:
        conn.rollback()
        _delete_local_upload(stored_image_path)
        raise

    created = _fetch_incidencia_by_id(conn, new_id)
    assert created is not None
    return _format_incidencia(created, request)


@app.put(
    "/items/{item_id}",
    response_model=IncidenciaOut,
    tags=["Incidencias"],
    summary="Actualizar incidencia existente (multipart/form-data o JSON)",
)
async def update_item(
    item_id: int,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: pyodbc.Connection = Depends(get_db),
) -> IncidenciaOut:
    del current_user
    existing = _fetch_incidencia_by_id(conn, item_id)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incidencia no encontrada.",
        )

    validated, uploaded_file = await _parse_incidencia_request(request)
    _ensure_categoria_exists(conn, validated.categoria_id)

    old_image_path = str(existing["imagen_url"])
    new_image_path = old_image_path
    replaced_image = False

    if uploaded_file is not None:
        new_image_path = await _save_uploaded_image(uploaded_file)
        replaced_image = True

    final_cost = float(validated.costo_estimado or 0.0)
    final_prioridad = _resolve_prioridad(final_cost, validated.prioridad)
    final_estado = validated.estado or str(existing["estado"])

    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            UPDATE dbo.Incidencias
            SET titulo = ?,
                referencia = ?,
                distrito = ?,
                categoria_id = ?,
                costo_estimado = ?,
                latitud = ?,
                longitud = ?,
                estado = ?,
                prioridad = ?,
                imagen_url = ?
            WHERE id = ?
            """,
            (
                validated.titulo,
                validated.referencia,
                validated.distrito,
                validated.categoria_id,
                round(final_cost, 2),
                round(validated.latitud, 6),
                round(validated.longitud, 6),
                final_estado,
                final_prioridad,
                new_image_path,
                item_id,
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        if replaced_image:
            _delete_local_upload(new_image_path)
        raise

    if replaced_image:
        _delete_local_upload(old_image_path)

    updated = _fetch_incidencia_by_id(conn, item_id)
    assert updated is not None
    return _format_incidencia(updated, request)


@app.patch(
    "/items/{item_id}/estado",
    response_model=IncidenciaOut,
    tags=["Incidencias"],
    summary="Actualizar estado de incidencia entre Activo y Resuelto",
)
def update_item_estado(
    item_id: int,
    payload: EstadoUpdateRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: pyodbc.Connection = Depends(get_db),
) -> IncidenciaOut:
    del current_user
    existing = _fetch_incidencia_by_id(conn, item_id)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incidencia no encontrada.",
        )

    cursor = conn.cursor()
    cursor.execute(
        "UPDATE dbo.Incidencias SET estado = ? WHERE id = ?",
        (payload.estado, item_id),
    )
    conn.commit()

    updated = _fetch_incidencia_by_id(conn, item_id)
    assert updated is not None
    return _format_incidencia(updated, request)


@app.delete(
    "/items/{item_id}",
    status_code=status.HTTP_200_OK,
    tags=["Incidencias"],
    summary="Eliminar una incidencia por ID",
)
def delete_item(
    item_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    conn: pyodbc.Connection = Depends(get_db),
) -> dict[str, Any]:
    del current_user
    existing = _fetch_incidencia_by_id(conn, item_id)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incidencia no encontrada.",
        )

    old_image_path = str(existing["imagen_url"])

    cursor = conn.cursor()
    cursor.execute("DELETE FROM dbo.Incidencias WHERE id = ?", (item_id,))
    conn.commit()

    _delete_local_upload(old_image_path)

    return {
        "message": "Incidencia eliminada correctamente.",
        "id": item_id,
    }
