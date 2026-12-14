import { Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { DISTRITOS_MANTARO } from '../../models/wanka.models';
import { ApiService } from '../../services/api.service';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class LoginComponent {
  private readonly fb = inject(FormBuilder);
  private readonly apiService = inject(ApiService);
  private readonly authService = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  readonly distritos = DISTRITOS_MANTARO;
  readonly mode = signal<'login' | 'register'>('login');
  readonly loading = signal(false);
  readonly errorMessage = signal<string | null>(null);
  readonly successMessage = signal<string | null>(null);

  readonly loginForm = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(6)]],
  });

  readonly registerForm = this.fb.nonNullable.group({
    nombre: ['', [Validators.required, Validators.minLength(3)]],
    email: ['', [Validators.required, Validators.email]],
    distrito: ['Huancayo Centro', [Validators.required]],
    password: ['', [Validators.required, Validators.minLength(6)]],
  });

  switchMode(target: 'login' | 'register'): void {
    this.mode.set(target);
    this.errorMessage.set(null);
    this.successMessage.set(null);
  }

  onLogin(): void {
    if (this.loginForm.invalid) {
      this.loginForm.markAllAsTouched();
      return;
    }

    this.loading.set(true);
    this.errorMessage.set(null);
    const payload = this.loginForm.getRawValue();

    this.apiService.login(payload).subscribe({
      next: (res) => {
        this.authService.saveSession(res, payload.email);
        this.loading.set(false);
        const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') || '/perfil';
        this.router.navigateByUrl(returnUrl);
      },
      error: (err: HttpErrorResponse) => {
        this.loading.set(false);
        this.errorMessage.set(this.extractError(err, 'Credenciales incorrectas o servidor no disponible.'));
      },
    });
  }

  onRegister(): void {
    if (this.registerForm.invalid) {
      this.registerForm.markAllAsTouched();
      return;
    }

    this.loading.set(true);
    this.errorMessage.set(null);
    this.successMessage.set(null);
    const payload = this.registerForm.getRawValue();

    this.apiService.register(payload).subscribe({
      next: (res) => {
        this.loading.set(false);
        if (res && (res.access_token || res.token)) {
          this.authService.saveSession(res, payload.email, payload.nombre);
          const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') || '/perfil';
          this.router.navigateByUrl(returnUrl);
        } else {
          this.successMessage.set('Cuenta creada correctamente. Ahora puedes iniciar sesión.');
          this.loginForm.patchValue({ email: payload.email, password: '' });
          this.mode.set('login');
        }
      },
      error: (err: HttpErrorResponse) => {
        this.loading.set(false);
        this.errorMessage.set(this.extractError(err, 'No se pudo completar el registro.'));
      },
    });
  }

  private extractError(err: HttpErrorResponse, fallback: string): string {
    if (err.status === 0) {
      return 'No se pudo conectar con el servidor en http://127.0.0.1:8000. Verifica que el backend esté activo.';
    }
    const detail = (err.error as Record<string, unknown>)?.['detail'];
    if (typeof detail === 'string') {
      return detail;
    }
    const message = (err.error as Record<string, unknown>)?.['message'];
    if (typeof message === 'string') {
      return message;
    }
    return fallback;
  }
}
