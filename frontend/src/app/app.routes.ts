import { Routes } from '@angular/router';
import { authGuard } from './guards/auth.guard';

export const routes: Routes = [
  { path: '', redirectTo: 'inicio', pathMatch: 'full' },
  {
    path: 'login',
    loadComponent: () => import('./pages/login/login').then((m) => m.LoginComponent),
  },
  {
    path: 'inicio',
    loadComponent: () => import('./pages/inicio/inicio').then((m) => m.InicioComponent),
  },
  {
    path: 'reportar',
    canActivate: [authGuard],
    loadComponent: () => import('./pages/reportar/reportar').then((m) => m.ReportarComponent),
  },
  {
    path: 'reportar/:id',
    canActivate: [authGuard],
    loadComponent: () => import('./pages/reportar/reportar').then((m) => m.ReportarComponent),
  },
  {
    path: 'incidencias',
    loadComponent: () =>
      import('./pages/incidencias/incidencias').then((m) => m.IncidenciasComponent),
  },
  {
    path: 'observatorio',
    loadComponent: () =>
      import('./pages/observatorio/observatorio').then((m) => m.ObservatorioComponent),
  },
  {
    path: 'perfil',
    canActivate: [authGuard],
    loadComponent: () => import('./pages/perfil/perfil').then((m) => m.PerfilComponent),
  },
  { path: '**', redirectTo: 'inicio' },
];
