import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { DetalleModalComponent } from '../../components/detalle-modal/detalle-modal';
import { Categoria, DISTRITOS_MANTARO, Incidencia } from '../../models/wanka.models';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-incidencias',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, DetalleModalComponent],
  templateUrl: './incidencias.html',
  styleUrl: './incidencias.css',
})
export class IncidenciasComponent implements OnInit {
  private readonly apiService = inject(ApiService);

  readonly distritos = DISTRITOS_MANTARO;
  readonly incidencias = signal<Incidencia[]>([]);
  readonly categorias = signal<Categoria[]>([]);
  readonly loading = signal(true);
  readonly errorMessage = signal<string | null>(null);

  readonly searchTerm = signal('');
  readonly selectedCategoria = signal('all');
  readonly selectedDistrito = signal('all');

  readonly selectedIncidencia = signal<Incidencia | null>(null);
  readonly deletingId = signal<number | null>(null);

  readonly filtradas = computed(() => {
    const query = this.searchTerm().trim().toLowerCase();
    const cat = this.selectedCategoria();
    const dist = this.selectedDistrito();

    return this.incidencias().filter((item) => {
      const matchesQuery =
        !query ||
        item.titulo.toLowerCase().includes(query) ||
        item.referencia.toLowerCase().includes(query);

      const matchesCat =
        cat === 'all' ||
        String(item.categoria_id) === cat ||
        item.categoria_nombre.toLowerCase() === cat.toLowerCase();

      const matchesDist = dist === 'all' || item.distrito === dist;

      return matchesQuery && matchesCat && matchesDist;
    });
  });

  ngOnInit(): void {
    this.cargarDatos();
  }

  cargarDatos(): void {
    this.loading.set(true);
    this.apiService.getCategorias().subscribe({
      next: (cats) => this.categorias.set(cats),
    });

    this.apiService.getItems().subscribe({
      next: (items) => {
        this.incidencias.set(items);
        this.loading.set(false);
      },
      error: () => {
        this.errorMessage.set('No se pudo cargar el catálogo de alertas.');
        this.loading.set(false);
      },
    });
  }

  verDetalle(item: Incidencia): void {
    this.selectedIncidencia.set({ ...item });
  }

  eliminarIncidencia(item: Incidencia): void {
    const confirmed = window.confirm(
      `¿Estás seguro de eliminar el reporte "${item.titulo}"? Esta acción no se puede deshacer.`
    );
    if (!confirmed) {
      return;
    }

    this.deletingId.set(item.id);
    this.errorMessage.set(null);

    this.apiService.deleteItem(item.id).subscribe({
      next: () => {
        this.incidencias.update((list) => list.filter((x) => x.id !== item.id));
        this.deletingId.set(null);
      },
      error: (err: HttpErrorResponse) => {
        this.deletingId.set(null);
        this.errorMessage.set(
          err.status === 0
            ? 'No se pudo conectar con http://127.0.0.1:8000 para eliminar el reporte.'
            : 'No se pudo eliminar el reporte seleccionado.'
        );
      },
    });
  }

  onImgError(event: Event): void {
    (event.target as HTMLImageElement).src = '/assets/incidencia-default.jpg';
  }
}
