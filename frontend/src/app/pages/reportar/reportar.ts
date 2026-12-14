import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  ViewChild,
  inject,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import * as L from 'leaflet';
import { Categoria, DISTRITOS_MANTARO } from '../../models/wanka.models';
import { ApiService } from '../../services/api.service';
import { createPinIcon } from '../../utils/leaflet-pins';

const HUANCAYO_LAT = -12.0651;
const HUANCAYO_LNG = -75.2049;

@Component({
  selector: 'app-reportar',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule],
  templateUrl: './reportar.html',
  styleUrl: './reportar.css',
})
export class ReportarComponent implements OnInit, AfterViewInit, OnDestroy {
  private readonly fb = inject(FormBuilder);
  private readonly apiService = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  @ViewChild('mapContainer') mapContainer?: ElementRef<HTMLDivElement>;

  readonly distritos = DISTRITOS_MANTARO;
  readonly categorias = signal<Categoria[]>([]);
  readonly isEditMode = signal(false);
  readonly editId = signal<number | null>(null);
  readonly submitting = signal(false);
  readonly loadingData = signal(false);
  readonly errorMessage = signal<string | null>(null);
  readonly successMessage = signal<string | null>(null);
  readonly imagePreview = signal<string | null>(null);
  readonly selectedFile = signal<File | null>(null);

  private map: L.Map | null = null;
  private marker: L.Marker | null = null;

  readonly form = this.fb.nonNullable.group({
    titulo: ['', [Validators.required, Validators.minLength(5), Validators.maxLength(160)]],
    categoria_id: ['', [Validators.required]],
    distrito: ['Huancayo Centro', [Validators.required]],
    referencia: ['', [Validators.required, Validators.minLength(4)]],
    costo_estimado: [null as number | null, [Validators.required, Validators.min(0)]],
    latitud: [HUANCAYO_LAT, [Validators.required]],
    longitud: [HUANCAYO_LNG, [Validators.required]],
  });

  ngOnInit(): void {
    this.apiService.getCategorias().subscribe({
      next: (cats) => {
        this.categorias.set(cats);
        if (!this.isEditMode() && cats.length > 0 && !this.form.controls.categoria_id.value) {
          this.form.patchValue({ categoria_id: String(cats[0].id) });
        }
      },
    });

    const idParam = this.route.snapshot.paramMap.get('id');
    if (idParam) {
      const id = Number(idParam);
      if (!Number.isNaN(id) && id > 0) {
        this.isEditMode.set(true);
        this.editId.set(id);
        this.loadIncidencia(id);
      }
    }
  }

  ngAfterViewInit(): void {
    this.initMap();
  }

  private loadIncidencia(id: number): void {
    this.loadingData.set(true);
    this.apiService.getItemById(id).subscribe({
      next: (item) => {
        this.form.patchValue({
          titulo: item.titulo,
          categoria_id: String(item.categoria_id),
          distrito: item.distrito,
          referencia: item.referencia,
          costo_estimado: item.costo_estimado,
          latitud: Number(item.latitud.toFixed(6)),
          longitud: Number(item.longitud.toFixed(6)),
        });
        if (item.imagen_url) {
          this.imagePreview.set(item.imagen_url);
        }
        this.setMapPoint(item.latitud, item.longitud);
        this.loadingData.set(false);
      },
      error: () => {
        this.errorMessage.set('No se pudo cargar la incidencia seleccionada para editar.');
        this.loadingData.set(false);
      },
    });
  }

  private initMap(): void {
    if (!this.mapContainer) {
      return;
    }

    const lat = this.form.controls.latitud.value || HUANCAYO_LAT;
    const lng = this.form.controls.longitud.value || HUANCAYO_LNG;

    this.map = L.map(this.mapContainer.nativeElement, {
      center: [lat, lng],
      zoom: 14,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(this.map);

    this.setMapPoint(lat, lng);

    this.map.on('click', (e: L.LeafletMouseEvent) => {
      const clickedLat = Number(e.latlng.lat.toFixed(6));
      const clickedLng = Number(e.latlng.lng.toFixed(6));
      this.form.patchValue({
        latitud: clickedLat,
        longitud: clickedLng,
      });
      this.setMapPoint(clickedLat, clickedLng);
    });

    setTimeout(() => {
      this.map?.invalidateSize();
    }, 100);
  }

  private setMapPoint(lat: number, lng: number): void {
    if (!this.map) {
      return;
    }
    if (this.marker) {
      this.marker.setLatLng([lat, lng]);
    } else {
      this.marker = L.marker([lat, lng], {
        icon: createPinIcon('red'),
      })
        .addTo(this.map)
        .bindPopup('<strong>Punto marcado</strong>');
    }
    this.marker.openPopup();
    this.map.panTo([lat, lng]);
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) {
      return;
    }

    const validTypes = ['image/png', 'image/jpeg', 'image/jpg'];
    if (!validTypes.includes(file.type)) {
      this.errorMessage.set('Solo se permiten imágenes PNG o JPEG.');
      return;
    }

    this.errorMessage.set(null);
    this.selectedFile.set(file);

    const reader = new FileReader();
    reader.onload = () => {
      this.imagePreview.set(typeof reader.result === 'string' ? reader.result : null);
    };
    reader.readAsDataURL(file);
  }

  clearImage(): void {
    this.selectedFile.set(null);
    this.imagePreview.set(null);
  }

  onSubmit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    const raw = this.form.getRawValue();
    const payload = {
      titulo: raw.titulo.trim(),
      categoria_id: Number(raw.categoria_id),
      distrito: raw.distrito,
      referencia: raw.referencia.trim(),
      costo_estimado: Number(raw.costo_estimado ?? 0),
      latitud: Number(raw.latitud),
      longitud: Number(raw.longitud),
      imagen: this.selectedFile(),
    };

    this.submitting.set(true);
    this.errorMessage.set(null);
    this.successMessage.set(null);

    const request$ =
      this.isEditMode() && this.editId()
        ? this.apiService.updateItem(this.editId()!, payload)
        : this.apiService.createItem(payload);

    request$.subscribe({
      next: () => {
        this.submitting.set(false);
        this.successMessage.set(
          this.isEditMode()
            ? 'Incidencia actualizada correctamente.'
            : 'Incidencia publicada correctamente.'
        );
        setTimeout(() => {
          this.router.navigate(['/incidencias']);
        }, 700);
      },
      error: (err: HttpErrorResponse) => {
        this.submitting.set(false);
        this.errorMessage.set(
          err.status === 0
            ? 'No se pudo conectar con el servidor en http://127.0.0.1:8000 para guardar el reporte.'
            : 'Ocurrió un error al guardar la incidencia. Revisa los datos e intenta nuevamente.'
        );
      },
    });
  }

  ngOnDestroy(): void {
    this.map?.remove();
    this.map = null;
  }
}
