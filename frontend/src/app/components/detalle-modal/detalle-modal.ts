import {
  Component,
  ElementRef,
  Input,
  OnChanges,
  OnDestroy,
  SimpleChanges,
  ViewChild,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import * as L from 'leaflet';
import { Incidencia } from '../../models/wanka.models';
import { createPinIcon } from '../../utils/leaflet-pins';

declare const bootstrap: {
  Modal: {
    getOrCreateInstance(element: Element): { show(): void; hide(): void };
  };
};

@Component({
  selector: 'app-detalle-modal',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './detalle-modal.html',
})
export class DetalleModalComponent implements OnChanges, OnDestroy {
  @Input() incidencia: Incidencia | null = null;
  @ViewChild('modalEl') modalEl?: ElementRef<HTMLDivElement>;
  @ViewChild('mapContainer') mapContainer?: ElementRef<HTMLDivElement>;

  private map: L.Map | null = null;
  private marker: L.Marker | null = null;

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['incidencia'] && this.incidencia) {
      this.openModal();
    }
  }

  openModal(): void {
    if (!this.modalEl) {
      setTimeout(() => this.openModal(), 0);
      return;
    }

    const modalEl = this.modalEl.nativeElement;
    const modalInstance = bootstrap.Modal.getOrCreateInstance(modalEl);

    const onShown = () => {
      modalEl.removeEventListener('shown.bs.modal', onShown);
      this.renderMap();
    };
    modalEl.addEventListener('shown.bs.modal', onShown);
    modalInstance.show();
  }

  private renderMap(): void {
    if (!this.incidencia || !this.mapContainer) {
      return;
    }

    const lat = Number(this.incidencia.latitud) || -12.0651;
    const lng = Number(this.incidencia.longitud) || -75.2049;

    if (!this.map) {
      this.map = L.map(this.mapContainer.nativeElement, {
        center: [lat, lng],
        zoom: 16,
      });

      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 19,
      }).addTo(this.map);
    } else {
      this.map.setView([lat, lng], 16);
    }

    if (this.marker) {
      this.marker.remove();
    }

    const pinColor =
      this.incidencia.estado === 'Resuelto'
        ? 'green'
        : this.incidencia.prioridad === 'Crítica'
          ? 'red'
          : 'amber';

    this.marker = L.marker([lat, lng], {
      icon: createPinIcon(pinColor),
    })
      .addTo(this.map)
      .bindPopup(`<strong>${this.incidencia.titulo}</strong><br>${this.incidencia.referencia}`)
      .openPopup();

    setTimeout(() => {
      this.map?.invalidateSize();
    }, 80);
  }

  onImgError(event: Event): void {
    const img = event.target as HTMLImageElement;
    img.src = '/assets/incidencia-default.jpg';
  }

  ngOnDestroy(): void {
    this.map?.remove();
    this.map = null;
  }
}
