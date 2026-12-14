import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import * as L from 'leaflet';
import { Categoria, DISTRITOS_MANTARO, Incidencia } from '../../models/wanka.models';
import { ApiService } from '../../services/api.service';
import { createPinIcon } from '../../utils/leaflet-pins';

interface CategoriaStat {
  nombre: string;
  total: number;
  porcentaje: number;
  color: string;
}

interface DistritoStat {
  nombre: string;
  total: number;
  resueltos: number;
  porcentajeTotal: number;
  porcentajeResueltos: number;
}

const CATEGORY_BAR_COLORS = ['#0056D2', '#D97706', '#DC2626', '#0EA5E9', '#7C3AED', '#16A34A'];

@Component({
  selector: 'app-observatorio',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './observatorio.html',
  styleUrl: './observatorio.css',
})
export class ObservatorioComponent implements OnInit, AfterViewInit, OnDestroy {
  private readonly apiService = inject(ApiService);

  @ViewChild('mapContainer') mapContainer?: ElementRef<HTMLDivElement>;

  readonly incidencias = signal<Incidencia[]>([]);
  readonly categorias = signal<Categoria[]>([]);
  readonly selectedIncidencia = signal<Incidencia | null>(null);
  readonly loading = signal(true);

  private map: L.Map | null = null;
  private markersLayer: L.LayerGroup | null = null;

  readonly totalActivas = computed(
    () => this.incidencias().filter((i) => i.estado === 'Activo').length
  );

  readonly statsPorCategoria = computed<CategoriaStat[]>(() => {
    const items = this.incidencias();
    const total = items.length;
    const catNames = new Set<string>([
      ...this.categorias().map((c) => c.nombre),
      ...items.map((i) => i.categoria_nombre),
    ]);

    return Array.from(catNames).map((nombre, index) => {
      const count = items.filter((i) => i.categoria_nombre === nombre).length;
      const matchedCat = this.categorias().find((c) => c.nombre === nombre);
      return {
        nombre,
        total: count,
        porcentaje: total > 0 ? Math.round((count / total) * 100) : 0,
        color: matchedCat?.color || CATEGORY_BAR_COLORS[index % CATEGORY_BAR_COLORS.length],
      };
    });
  });

  readonly statsPorDistrito = computed<DistritoStat[]>(() => {
    const items = this.incidencias();
    const totalGeneral = items.length;

    return DISTRITOS_MANTARO.map((distrito) => {
      const delDistrito = items.filter((i) => i.distrito === distrito);
      const total = delDistrito.length;
      const resueltos = delDistrito.filter((i) => i.estado === 'Resuelto').length;
      return {
        nombre: distrito,
        total,
        resueltos,
        porcentajeTotal: totalGeneral > 0 ? Math.round((total / totalGeneral) * 100) : 0,
        porcentajeResueltos: total > 0 ? Math.round((resueltos / total) * 100) : 0,
      };
    });
  });

  ngOnInit(): void {
    this.apiService.getCategorias().subscribe({
      next: (cats) => this.categorias.set(cats),
    });

    this.apiService.getItems().subscribe({
      next: (items) => {
        this.incidencias.set(items);
        this.loading.set(false);
        this.renderMarkers();
      },
      error: () => {
        this.loading.set(false);
      },
    });
  }

  ngAfterViewInit(): void {
    this.initMap();
  }

  private initMap(): void {
    if (!this.mapContainer) {
      return;
    }

    this.map = L.map(this.mapContainer.nativeElement, {
      center: [-12.0651, -75.2049],
      zoom: 13,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(this.map);

    this.markersLayer = L.layerGroup().addTo(this.map);
    this.renderMarkers();

    setTimeout(() => {
      this.map?.invalidateSize();
    }, 100);
  }

  private renderMarkers(): void {
    if (!this.map || !this.markersLayer) {
      return;
    }

    this.markersLayer.clearLayers();
    const items = this.incidencias();
    const bounds: L.LatLngTuple[] = [];

    for (const item of items) {
      const lat = Number(item.latitud);
      const lng = Number(item.longitud);
      if (Number.isNaN(lat) || Number.isNaN(lng)) {
        continue;
      }

      const color =
        item.estado === 'Resuelto' ? 'green' : item.prioridad === 'Crítica' ? 'red' : 'amber';

      const marker = L.marker([lat, lng], {
        icon: createPinIcon(color),
      }).bindPopup(
        `<strong>${item.titulo}</strong><br>${item.distrito} • ${item.estado}`
      );

      marker.on('click', () => {
        this.selectedIncidencia.set(item);
      });

      marker.addTo(this.markersLayer);
      bounds.push([lat, lng]);
    }

    if (bounds.length > 1) {
      this.map.fitBounds(bounds, { padding: [36, 36], maxZoom: 14 });
    }
  }

  ngOnDestroy(): void {
    this.map?.remove();
    this.map = null;
  }
}
