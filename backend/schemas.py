"""Esquemas Pydantic v2 con validaciones estrictas sincronizados con el frontend Angular."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DISTRITOS_MANTARO = (
    "Huancayo Centro",
    "El Tambo",
    "Chilca",
    "Pilcomayo",
)
_DISTRITO_ALIASES = {
    "huancayo": "Huancayo Centro",
    "huancayo centro": "Huancayo Centro",
    "el tambo": "El Tambo",
    "chilca": "Chilca",
    "pilcomayo": "Pilcomayo",
}


def _normalize_distrito_value(value: str) -> str:
    cleaned = " ".join(value.strip().split())
    return _DISTRITO_ALIASES.get(cleaned.lower(), cleaned)

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


class UsuarioOut(BaseModel):
    id: int
    nombre: str
    email: str
    distrito: str = "Huancayo Centro"
    verificado: bool = True
    fecha_registro: str | None = None


class RegisterRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "Rosa Quispe Huamán",
                "email": "rosa@wankaalerta.pe",
                "password": "123456",
                "distrito": "Huancayo Centro",
            }
        }
    )

    nombre: str = Field(..., min_length=3, max_length=100)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    distrito: str = Field(default="Huancayo Centro", min_length=2, max_length=60)

    @field_validator("nombre", "distrito", mode="before")
    @classmethod
    def _strip_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("El correo electrónico es obligatorio.")
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Ingresa un correo electrónico válido.")
        return cleaned

    @field_validator("distrito")
    @classmethod
    def _validate_distrito(cls, value: str) -> str:
        return _normalize_distrito_value(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "carlos@wankaalerta.pe",
                "password": "123456",
            }
        }
    )

    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("El correo electrónico es obligatorio.")
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Ingresa un correo electrónico válido.")
        return cleaned


class AuthResponse(BaseModel):
    id: int
    nombre: str
    email: str
    distrito: str
    verificado: bool = True
    access_token: str
    token_type: str = "bearer"
    user: UsuarioOut


class CategoriaOut(BaseModel):
    id: int
    nombre: str
    descripcion: str | None = None
    icono: str | None = None
    color: str | None = None


class IncidenciaPayload(BaseModel):
    """Soporta los campos exactos del frontend (referencia, costo_estimado) y alias (descripcion, monto)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "titulo": "Bache en Av. Giráldez cuadra 3",
                "categoria_id": 1,
                "distrito": "Huancayo Centro",
                "descripcion": "Av. Giráldez esquina con Jr. Moquegua",
                "monto": 2500.0,
                "latitud": -12.0685,
                "longitud": -75.2091,
                "usuario_id": 1,
            }
        }
    )

    titulo: str = Field(..., min_length=5, max_length=150)
    categoria_id: int = Field(..., gt=0)
    distrito: str = Field(..., min_length=2, max_length=60)
    referencia: str | None = Field(default=None, min_length=4, max_length=500)
    descripcion: str | None = Field(default=None, min_length=4, max_length=500)
    costo_estimado: float | None = Field(default=None, ge=0)
    monto: float | None = Field(default=None, ge=0)
    latitud: float = Field(..., ge=-90, le=90)
    longitud: float = Field(..., ge=-180, le=180)
    prioridad: Literal["Crítica", "Normal"] | None = None
    estado: Literal["Activo", "Resuelto"] | None = None
    usuario_id: int | None = Field(default=None, gt=0)

    @field_validator("titulo", "distrito", "referencia", "descripcion", mode="before")
    @classmethod
    def _strip_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("distrito")
    @classmethod
    def _validate_distrito(cls, value: str) -> str:
        normalized = _normalize_distrito_value(value)
        if normalized not in DISTRITOS_MANTARO:
            raise ValueError(
                f"Distrito no válido. Valores permitidos: {', '.join(DISTRITOS_MANTARO)}."
            )
        return normalized

    @model_validator(mode="after")
    def _normalize_aliases(self) -> IncidenciaPayload:
        resolved_ref = self.referencia if self.referencia is not None else self.descripcion
        if not resolved_ref:
            raise ValueError("El campo referencia (o descripcion) es obligatorio.")
        self.referencia = resolved_ref
        self.descripcion = resolved_ref

        resolved_cost = self.costo_estimado if self.costo_estimado is not None else self.monto
        if resolved_cost is None:
            raise ValueError("El campo costo_estimado (o monto) es obligatorio.")
        if resolved_cost < 0:
            raise ValueError("El monto estimado debe ser mayor o igual a 0.")
        self.costo_estimado = float(resolved_cost)
        self.monto = float(resolved_cost)
        return self


class EstadoUpdateRequest(BaseModel):
    estado: Literal["Activo", "Resuelto"]


class IncidenciaOut(BaseModel):
    id: int
    titulo: str
    referencia: str
    descripcion: str
    distrito: str
    categoria_id: int
    categoria_nombre: str
    costo_estimado: float
    monto: float
    latitud: float
    longitud: float
    estado: Literal["Activo", "Resuelto"]
    prioridad: Literal["Crítica", "Normal"]
    imagen_url: str
    usuario_id: int
    usuario_nombre: str
    usuario_email: str
    created_at: str
    fecha_registro: str
