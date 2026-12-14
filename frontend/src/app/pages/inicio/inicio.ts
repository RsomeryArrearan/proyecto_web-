import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { DetalleModalComponent } from '../../components/detalle-modal/detalle-modal';
import { Incidencia } from '../../models/wanka.models';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-inicio',
  standalone: true,
  imports: [CommonModule, RouterLink, DetalleModalComponent],
  templateUrl: './inicio.html',
  styleUrl: './inicio.css',
})
export class InicioComponent implements OnInit {
  private readonly apiService = inject(ApiService);

  readonly incidencias = signal<Incidencia[]>([]);
  readonly loading = signal(true);
  readonly selectedIncidencia = signal<Incidencia | null>(null);

  readonly alertaCritica = computed(() => {
    const items = this.incidencias();
    return (
      items.find((i) => i.prioridad === 'Crítica' && i.estado === 'Activo') ??
      items.find((i) => i.estado === 'Activo') ??
      items[0] ??
      null
    );
  });

  readonly totalReportes = computed(() => this.incidencias().length);

  readonly casosResueltos = computed(
    () => this.incidencias().filter((i) => i.estado === 'Resuelto').length
  );

  readonly presupuestoEstimado = computed(() =>
    this.incidencias().reduce((sum, item) => sum + (Number(item.costo_estimado) || 0), 0)
  );

  readonly distritosActivos = computed(() => {
    const distinct = new Set(this.incidencias().map((i) => i.distrito).filter(Boolean));
    return distinct.size > 0 ? distinct.size : 4;
  });

  readonly recientes = computed(() => {
    return [...this.incidencias()]
      .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
      .slice(0, 3);
  });

  ngOnInit(): void {
    this.apiService.getItems().subscribe({
      next: (items) => {
        this.incidencias.set(items);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
      },
    });
  }

  verDetalle(item: Incidencia): void {
    this.selectedIncidencia.set({ ...item });
  }

  onImgError(event: Event): void {
    (event.target as HTMLImageElement).src = '/assets/incidencia-default.jpg';
  }

  tiempoRelativo(fechaIso: string): string {
    const fecha = new Date(fechaIso);
    if (Number.isNaN(fecha.getTime())) {
      return 'Reciente';
    }
    const diffHoras = Math.floor((Date.now() - fecha.getTime()) / (1000 * 60 * 60));
    if (diffHoras < 1) return 'Hace unos minutos';
    if (diffHoras < 24) return `Hace ${diffHoras} h`;
    const diffDias = Math.floor(diffHoras / 24);
    return diffDias === 1 ? 'Hace 1 día' : `Hace ${diffDias} días`;
  }
}
