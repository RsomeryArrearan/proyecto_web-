import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, catchError, map, of, tap, throwError } from 'rxjs';
import {
  AuthResponse,
  Categoria,
  Incidencia,
  IncidenciaFormPayload,
  LoginPayload,
  RegisterPayload,
} from '../models/wanka.models';

const FALLBACK_CATEGORIAS: Categoria[] = [
  { id: 1, nombre: 'Baches y Pistas', icono: 'bi-cone-striped', color: '#DC2626' },
  { id: 2, nombre: 'Alumbrado Público', icono: 'bi-lightbulb', color: '#D97706' },
  { id: 3, nombre: 'Residuos y Limpieza', icono: 'bi-trash3', color: '#0056D2' },
  { id: 4, nombre: 'Agua y Desagüe', icono: 'bi-droplet', color: '#0EA5E9' },
  { id: 5, nombre: 'Seguridad Vecinal', icono: 'bi-shield-exclamation', color: '#7C3AED' },
];

const FALLBACK_ITEMS: Incidencia[] = [
  {
    id: 1,
    titulo: 'Hundimiento y bache profundo en Av. Ferrocarril',
    referencia: 'Av. Ferrocarril cuadra 8, frente al mercado',
    distrito: 'Huancayo Centro',
    categoria_id: 1,
    categoria_nombre: 'Baches y Pistas',
    costo_estimado: 4800,
    latitud: -12.0672,
    longitud: -75.2078,
    estado: 'Activo',
    prioridad: 'Crítica',
    imagen_url: '/assets/incidencia-default.jpg',
    usuario_id: 1,
    usuario_nombre: 'Carlos Mendoza',
    created_at: new Date(Date.now() - 2 * 3600 * 1000).toISOString(),
  },
  {
    id: 2,
    titulo: 'Poste de alumbrado sin luminaria en parque Tupac Amaru',
    referencia: 'Jr. Nemesio Raez y Parque Túpac Amaru',
    distrito: 'El Tambo',
    categoria_id: 2,
    categoria_nombre: 'Alumbrado Público',
    costo_estimado: 1950,
    latitud: -12.0538,
    longitud: -75.2145,
    estado: 'Activo',
    prioridad: 'Normal',
    imagen_url: '/assets/incidencia-default.jpg',
    usuario_id: 2,
    usuario_nombre: 'Lucía Paredes',
    created_at: new Date(Date.now() - 6 * 3600 * 1000).toISOString(),
  },
  {
    id: 3,
    titulo: 'Fuga de agua potable y aniego en Av. 9 de Diciembre',
    referencia: 'Av. 9 de Diciembre cuadra 4',
    distrito: 'Chilca',
    categoria_id: 4,
    categoria_nombre: 'Agua y Desagüe',
    costo_estimado: 3200,
    latitud: -12.0815,
    longitud: -75.2031,
    estado: 'Resuelto',
    prioridad: 'Normal',
    imagen_url: '/assets/incidencia-default.jpg',
    usuario_id: 1,
    usuario_nombre: 'Carlos Mendoza',
    created_at: new Date(Date.now() - 26 * 3600 * 1000).toISOString(),
  },
  {
    id: 4,
    titulo: 'Acumulación de desmonte en cruce hacia Pilcomayo',
    referencia: 'Av. Coronel Santivañez altura puente',
    distrito: 'Pilcomayo',
    categoria_id: 3,
    categoria_nombre: 'Residuos y Limpieza',
    costo_estimado: 1400,
    latitud: -12.0504,
    longitud: -75.2422,
    estado: 'Activo',
    prioridad: 'Normal',
    imagen_url: '/assets/incidencia-default.jpg',
    usuario_id: 3,
    usuario_nombre: 'Marco Quispe',
    created_at: new Date(Date.now() - 48 * 3600 * 1000).toISOString(),
  },
  {
    id: 5,
    titulo: 'Semáforo averiado en intersección Calle Real y Breña',
    referencia: 'Calle Real con Jr. Breña',
    distrito: 'Huancayo Centro',
    categoria_id: 5,
    categoria_nombre: 'Seguridad Vecinal',
    costo_estimado: 2600,
    latitud: -12.0651,
    longitud: -75.2049,
    estado: 'Resuelto',
    prioridad: 'Normal',
    imagen_url: '/assets/incidencia-default.jpg',
    usuario_id: 2,
    usuario_nombre: 'Lucía Paredes',
    created_at: new Date(Date.now() - 72 * 3600 * 1000).toISOString(),
  },
  {
    id: 6,
    titulo: 'Fisura en vereda escolar I.E. Mariscal Castilla',
    referencia: 'Av. Mariscal Castilla cuadra 22',
    distrito: 'El Tambo',
    categoria_id: 1,
    categoria_nombre: 'Baches y Pistas',
    costo_estimado: 2100,
    latitud: -12.0479,
    longitud: -75.2198,
    estado: 'Activo',
    prioridad: 'Normal',
    imagen_url: '/assets/incidencia-default.jpg',
    usuario_id: 1,
    usuario_nombre: 'Carlos Mendoza',
    created_at: new Date(Date.now() - 96 * 3600 * 1000).toISOString(),
  },
];

@Injectable({
  providedIn: 'root',
})
export class ApiService {
  private readonly http = inject(HttpClient);
  readonly baseUrl = 'http://127.0.0.1:8000';
  readonly backendOffline = signal(false);

  register(payload: RegisterPayload): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.baseUrl}/register`, payload);
  }

  login(payload: LoginPayload): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.baseUrl}/login`, payload);
  }

  getCategorias(): Observable<Categoria[]> {
    return this.http.get<unknown>(`${this.baseUrl}/categorias`).pipe(
      tap(() => this.backendOffline.set(false)),
      map((res) => this.normalizeCategorias(res)),
      catchError((err: HttpErrorResponse) => {
        if (err.status === 0) {
          this.backendOffline.set(true);
          return of(FALLBACK_CATEGORIAS);
        }
        return throwError(() => err);
      })
    );
  }

  getItems(): Observable<Incidencia[]> {
    return this.http.get<unknown>(`${this.baseUrl}/items`).pipe(
      tap(() => this.backendOffline.set(false)),
      map((res) => this.normalizeItems(res)),
      catchError((err: HttpErrorResponse) => {
        if (err.status === 0) {
          this.backendOffline.set(true);
          return of(FALLBACK_ITEMS);
        }
        return throwError(() => err);
      })
    );
  }

  getItemById(id: number): Observable<Incidencia> {
    return this.http.get<unknown>(`${this.baseUrl}/items/${id}`).pipe(
      tap(() => this.backendOffline.set(false)),
      map((res) => this.normalizeItem(res as Record<string, unknown>)),
      catchError((err: HttpErrorResponse) => {
        if (err.status === 0) {
          this.backendOffline.set(true);
          const found = FALLBACK_ITEMS.find((item) => item.id === id);
          if (found) {
            return of(found);
          }
        }
        return throwError(() => err);
      })
    );
  }

  createItem(payload: IncidenciaFormPayload): Observable<Incidencia> {
    const formData = this.buildFormData(payload);
    return this.http
      .post<Record<string, unknown>>(`${this.baseUrl}/items`, formData)
      .pipe(map((res) => this.normalizeItem(res)));
  }

  updateItem(id: number, payload: IncidenciaFormPayload): Observable<Incidencia> {
    const body = payload.imagen ? this.buildFormData(payload) : this.buildJsonBody(payload);
    return this.http
      .put<Record<string, unknown>>(`${this.baseUrl}/items/${id}`, body)
      .pipe(map((res) => this.normalizeItem(res)));
  }

  cambiarEstadoItem(id: number, estado: 'Activo' | 'Resuelto'): Observable<Incidencia> {
    return this.http
      .patch<Record<string, unknown>>(`${this.baseUrl}/items/${id}/estado`, { estado })
      .pipe(map((res) => this.normalizeItem(res)));
  }

  deleteItem(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/items/${id}`);
  }

  private buildFormData(payload: IncidenciaFormPayload): FormData {
    const formData = new FormData();
    formData.append('titulo', payload.titulo);
    formData.append('categoria_id', String(payload.categoria_id));
    formData.append('distrito', payload.distrito);
    formData.append('referencia', payload.referencia);
    formData.append('costo_estimado', String(payload.costo_estimado));
    formData.append('latitud', String(payload.latitud));
    formData.append('longitud', String(payload.longitud));
    if (payload.imagen) {
      formData.append('imagen', payload.imagen);
    }
    return formData;
  }

  private buildJsonBody(payload: IncidenciaFormPayload): Record<string, unknown> {
    return {
      titulo: payload.titulo,
      categoria_id: Number(payload.categoria_id),
      distrito: payload.distrito,
      referencia: payload.referencia,
      costo_estimado: Number(payload.costo_estimado),
      latitud: Number(payload.latitud),
      longitud: Number(payload.longitud),
    };
  }

  private normalizeCategorias(res: unknown): Categoria[] {
    const list = Array.isArray(res)
      ? res
      : ((res as Record<string, unknown>)?.['categorias'] ??
          (res as Record<string, unknown>)?.['data'] ??
          []) as unknown[];

    if (!Array.isArray(list)) {
      return FALLBACK_CATEGORIAS;
    }

    return list.map((raw, index) => {
      const obj = raw as Record<string, unknown>;
      return {
        id: Number(obj['id'] ?? index + 1),
        nombre: String(obj['nombre'] ?? obj['name'] ?? 'General'),
        icono: typeof obj['icono'] === 'string' ? obj['icono'] : undefined,
        color: typeof obj['color'] === 'string' ? obj['color'] : undefined,
      };
    });
  }

  private normalizeItems(res: unknown): Incidencia[] {
    const list = Array.isArray(res)
      ? res
      : ((res as Record<string, unknown>)?.['items'] ??
          (res as Record<string, unknown>)?.['data'] ??
          []) as unknown[];

    if (!Array.isArray(list)) {
      return [];
    }

    return list.map((raw) => this.normalizeItem(raw as Record<string, unknown>));
  }

  private normalizeItem(raw: Record<string, unknown>): Incidencia {
    const rawCat = raw['categoria'];
    const categoriaNombre =
      typeof raw['categoria_nombre'] === 'string'
        ? raw['categoria_nombre']
        : typeof rawCat === 'string'
          ? rawCat
          : typeof (rawCat as Record<string, unknown>)?.['nombre'] === 'string'
            ? String((rawCat as Record<string, unknown>)['nombre'])
            : 'Incidencia';

    const categoriaId = Number(
      raw['categoria_id'] ??
        (typeof rawCat === 'object' && rawCat !== null
          ? (rawCat as Record<string, unknown>)['id']
          : 1) ??
        1
    );

    const rawEstado = String(raw['estado'] ?? 'Activo').toLowerCase();
    const estado: 'Activo' | 'Resuelto' = rawEstado === 'resuelto' ? 'Resuelto' : 'Activo';

    const rawImg = raw['imagen_url'] ?? raw['imagen'] ?? raw['foto_url'];
    let imagenUrl = '/assets/incidencia-default.jpg';
    if (typeof rawImg === 'string' && rawImg.trim().length > 0) {
      imagenUrl = rawImg.startsWith('http') || rawImg.startsWith('/') || rawImg.startsWith('data:')
        ? rawImg
        : `${this.baseUrl}/${rawImg.replace(/^\/+/, '')}`;
    }

    const rawPrioridad = String(raw['prioridad'] ?? '');
    const esCritica = raw['es_critica'] === true || rawPrioridad.toLowerCase() === 'crítica' || rawPrioridad.toLowerCase() === 'critica';

    return {
      id: Number(raw['id'] ?? 0),
      titulo: String(raw['titulo'] ?? 'Incidencia vecinal'),
      referencia: String(raw['referencia'] ?? raw['direccion'] ?? 'Sin referencia'),
      distrito: String(raw['distrito'] ?? 'Huancayo Centro'),
      categoria_id: categoriaId,
      categoria_nombre: categoriaNombre,
      costo_estimado: Number(raw['costo_estimado'] ?? raw['presupuesto'] ?? 0),
      latitud: Number(raw['latitud'] ?? raw['lat'] ?? -12.0651),
      longitud: Number(raw['longitud'] ?? raw['lng'] ?? -75.2049),
      estado,
      prioridad: esCritica ? 'Crítica' : 'Normal',
      imagen_url: imagenUrl,
      usuario_id: raw['usuario_id'] !== undefined ? Number(raw['usuario_id']) : undefined,
      usuario_nombre: typeof raw['usuario_nombre'] === 'string' ? raw['usuario_nombre'] : undefined,
      usuario_email: typeof raw['usuario_email'] === 'string' ? raw['usuario_email'] : undefined,
      created_at: String(raw['created_at'] ?? raw['fecha_registro'] ?? new Date().toISOString()),
    };
  }
}
