import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { Incidencia } from '../../models/wanka.models';
import { ApiService } from '../../services/api.service';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-perfil',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './perfil.html',
  styleUrl: './perfil.css',
})
export class PerfilComponent implements OnInit {
  private readonly apiService = inject(ApiService);
  private readonly authService = inject(AuthService);

  readonly usuario = this.authService.currentUser;
  readonly incidencias = signal<Incidencia[]>([]);
  readonly loading = signal(true);
  readonly errorMessage = signal<string | null>(null);
  readonly busyId = signal<number | null>(null);

  readonly iniciales = computed(() => {
    const nombre = this.usuario()?.nombre?.trim() || 'V';
    const parts = nombre.split(/\s+/);
    return parts
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() || '')
      .join('');
  });

  readonly misReportes = computed(() => {
    const user = this.usuario();
    if (!user) {
      return [];
    }

    return this.incidencias().filter((item) => {
      if (item.usuario_id !== undefined && user.id !== undefined) {
        return item.usuario_id === user.id;
      }
      if (item.usuario_email && user.email) {
        return item.usuario_email.toLowerCase() === user.email.toLowerCase();
      }
      if (item.usuario_nombre && user.nombre) {
        return item.usuario_nombre.toLowerCase() === user.nombre.toLowerCase();
      }
      return false;
    });
  });

  readonly totalPublicados = computed(() => this.misReportes().length);
  readonly totalActivos = computed(
    () => this.misReportes().filter((i) => i.estado === 'Activo').length
  );
  readonly totalResueltos = computed(
    () => this.misReportes().filter((i) => i.estado === 'Resuelto').length
  );

  ngOnInit(): void {
    this.apiService.getItems().subscribe({
      next: (items) => {
        this.incidencias.set(items);
        this.loading.set(false);
      },
      error: () => {
        this.errorMessage.set('No se pudieron cargar tus reportes.');
        this.loading.set(false);
      },
    });
  }

  marcarResuelto(item: Incidencia): void {
    if (item.estado === 'Resuelto') {
      return;
    }

    this.busyId.set(item.id);
    this.errorMessage.set(null);

    this.apiService.cambiarEstadoItem(item.id, 'Resuelto').subscribe({
      next: (updated) => {
        this.incidencias.update((list) =>
          list.map((row) =>
            row.id === item.id ? { ...row, estado: updated?.estado || 'Resuelto' } : row
          )
        );
        this.busyId.set(null);
      },
      error: (err: HttpErrorResponse) => {
        this.busyId.set(null);
        this.errorMessage.set(
          err.status === 0
            ? 'No se pudo conectar con http://127.0.0.1:8000 para actualizar el estado.'
            : 'No se pudo cambiar el estado del reporte.'
        );
      },
    });
  }

  eliminarReporte(item: Incidencia): void {
    const confirmed = window.confirm(
      `¿Deseas eliminar tu reporte "${item.titulo}"? Esta acción no se puede deshacer.`
    );
    if (!confirmed) {
      return;
    }

    this.busyId.set(item.id);
    this.errorMessage.set(null);

    this.apiService.deleteItem(item.id).subscribe({
      next: () => {
        this.incidencias.update((list) => list.filter((row) => row.id !== item.id));
        this.busyId.set(null);
      },
      error: (err: HttpErrorResponse) => {
        this.busyId.set(null);
        this.errorMessage.set(
          err.status === 0
            ? 'No se pudo conectar con http://127.0.0.1:8000 para eliminar el reporte.'
            : 'No se pudo eliminar el reporte.'
        );
      },
    });
  }

  onImgError(event: Event): void {
    (event.target as HTMLImageElement).src = '/assets/incidencia-default.jpg';
  }
}
