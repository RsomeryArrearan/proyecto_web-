import { Injectable, computed, signal } from '@angular/core';
import { AuthResponse, Usuario } from '../models/wanka.models';

const TOKEN_KEY = 'wanka_token';
const USER_KEY = 'wanka_user';

@Injectable({
  providedIn: 'root',
})
export class AuthService {
  private readonly userSignal = signal<Usuario | null>(this.readStoredUser());

  readonly currentUser = this.userSignal.asReadonly();
  readonly isLoggedIn = computed(() => this.userSignal() !== null && !!this.getToken());

  getToken(): string | null {
    return localStorage.getItem(TOKEN_KEY);
  }

  saveSession(response: AuthResponse, fallbackEmail?: string, fallbackNombre?: string): Usuario {
    const token = response.access_token || response.token || 'session-token';
    const rawUser = response.user || response.usuario;
    const user: Usuario = {
      id: rawUser?.id ?? response.id ?? 1,
      nombre: rawUser?.nombre ?? response.nombre ?? fallbackNombre ?? 'Vecino de Huancayo',
      email: rawUser?.email ?? response.email ?? fallbackEmail ?? '',
      distrito: rawUser?.distrito ?? response.distrito ?? 'Huancayo Centro',
      verificado: rawUser?.verificado ?? true,
    };

    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
    this.userSignal.set(user);
    return user;
  }

  logout(): void {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    this.userSignal.set(null);
  }

  private readStoredUser(): Usuario | null {
    try {
      const token = localStorage.getItem(TOKEN_KEY);
      const raw = localStorage.getItem(USER_KEY);
      if (!token || !raw) {
        return null;
      }
      return JSON.parse(raw) as Usuario;
    } catch {
      return null;
    }
  }
}
