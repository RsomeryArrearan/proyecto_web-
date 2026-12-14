# WankaAlerta Backend (FastAPI + Uvicorn + pyodbc)

Backend REST 100% sincronizado con el frontend Angular (`frontend/`) para la plataforma ciudadana **WankaAlerta** (Huancayo y Valle del Mantaro), construido únicamente con `uv`, `fastapi`, `uvicorn`, `pyodbc` y `python-multipart` conectado a **SQL Server** (esquema 3FN).

## Estructura modular

- `database.py`: Conexión `pyodbc` a SQL Server, inicialización automática de BD `WankaAlerta`, tablas 3FN (`Categorias`, `Usuarios`, `Incidencias`), seed inicial y funciones SHA-256 (`hash_password`, `verify_password`) + JWT HS256.
- `schemas.py`: Modelos Pydantic v2 con validaciones de correo, distritos del Valle del Mantaro, coordenadas geográficas (`latitud`, `longitud`) y montos no negativos.
- `main.py`: API RESTful FastAPI, CORS para `localhost:4200` / `127.0.0.1:4200` y montaje estático `/uploads`.
- `sql/schema.sql`: Script SQL Server 3FN de referencia.

## Ejecución

Desde `backend/`:

```powershell
uv sync
uv run uvicorn main:app --port 8000
```

Con recarga automática en desarrollo:

```powershell
uv run uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Documentación interactiva:
- Swagger UI: `http://127.0.0.1:8000/docs`
- Healthcheck: `http://127.0.0.1:8000/health`

## Usuarios de prueba (Seed)

Contraseña para todos: `wanka123` (almacenada con hash SHA-256)
- `carlos@wankaalerta.pe` (Carlos Mendoza — Huancayo Centro)
- `lucia@wankaalerta.pe` (Lucía Paredes — El Tambo)
- `marco@wankaalerta.pe` (Marco Quispe — Pilcomayo)

## Endpoints principales

- `POST /register` — Registro de vecino (devuelve `id`, `nombre`, `email`, `distrito`, `access_token`, `user`)
- `POST /login` — Inicio de sesión validando hash SHA-256 (`401` si es incorrecto)
- `GET /me` — Perfil del usuario autenticado
- `GET /categorias` — Categorías de incidencias sincronizadas con el frontend
- `GET /items` — Listado de incidencias (soporta `?categoria_id=`, `?distrito=`, `?usuario_id=`, `?estado=`, `?q=`)
- `GET /items/{id}` — Detalle de incidencia
- `POST /items` — Crear incidencia (`multipart/form-data` o `application/json`)
- `PUT /items/{id}` — Actualizar incidencia (`multipart/form-data` o `application/json`, requiere Bearer token)
- `PATCH /items/{id}/estado` — Cambiar estado `Activo` / `Resuelto` (requiere Bearer token)
- `DELETE /items/{id}` — Eliminar incidencia (requiere Bearer token)
