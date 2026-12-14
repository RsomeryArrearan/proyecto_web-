export const DISTRITOS_MANTARO = [
  'Huancayo Centro',
  'El Tambo',
  'Chilca',
  'Pilcomayo',
] as const;

export type DistritoMantaro = (typeof DISTRITOS_MANTARO)[number];

export interface Categoria {
  id: number;
  nombre: string;
  icono?: string;
  color?: string;
}

export interface Usuario {
  id: number;
  nombre: string;
  email: string;
  distrito?: string;
  verificado?: boolean;
}

export interface AuthResponse {
  access_token?: string;
  token?: string;
  token_type?: string;
  user?: Usuario;
  usuario?: Usuario;
  id?: number;
  nombre?: string;
  email?: string;
  distrito?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  nombre: string;
  email: string;
  password: string;
  distrito?: string;
}

export interface Incidencia {
  id: number;
  titulo: string;
  referencia: string;
  distrito: string;
  categoria_id: number;
  categoria_nombre: string;
  costo_estimado: number;
  latitud: number;
  longitud: number;
  estado: 'Activo' | 'Resuelto';
  prioridad?: 'Crítica' | 'Normal';
  imagen_url: string;
  usuario_id?: number;
  usuario_nombre?: string;
  usuario_email?: string;
  created_at: string;
}

export interface IncidenciaFormPayload {
  titulo: string;
  categoria_id: number;
  distrito: string;
  referencia: string;
  costo_estimado: number;
  latitud: number;
  longitud: number;
  imagen?: File | null;
}
