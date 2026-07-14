import { Routes } from '@angular/router';

import { authGuard } from './core/guards/auth.guard';

export const routes: Routes = [
  {
    path: 'login',
    loadComponent: () => import('./features/auth/login/login').then((m) => m.LoginComponent),
    title: 'Sign in — Green 6G Simulator',
  },
  {
    path: '',
    loadComponent: () => import('./layout/shell/shell').then((m) => m.ShellComponent),
    canActivate: [authGuard],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
      {
        path: 'dashboard',
        loadComponent: () => import('./features/dashboard/dashboard').then((m) => m.DashboardComponent),
        title: 'Dashboard — Green 6G Simulator',
      },
      {
        path: 'simulations',
        loadComponent: () => import('./features/simulations/simulations').then((m) => m.SimulationsComponent),
        title: 'Simulations — Green 6G Simulator',
      },
      {
        path: 'base-stations',
        loadComponent: () => import('./features/base-stations/base-stations').then((m) => m.BaseStationsComponent),
        title: 'Base Stations — Green 6G Simulator',
      },
      {
        path: 'ai-decisions',
        loadComponent: () => import('./features/ai-decisions/ai-decisions').then((m) => m.AiDecisionsComponent),
        title: 'AI Decisions — Green 6G Simulator',
      },
      {
        path: 'energy',
        loadComponent: () => import('./features/energy/energy').then((m) => m.EnergyComponent),
        title: 'Energy — Green 6G Simulator',
      },
      {
        path: 'carbon',
        loadComponent: () => import('./features/carbon/carbon').then((m) => m.CarbonComponent),
        title: 'Carbon — Green 6G Simulator',
      },
      {
        path: 'reports',
        loadComponent: () => import('./features/reports/reports').then((m) => m.ReportsComponent),
        title: 'Reports — Green 6G Simulator',
      },
      {
        path: 'settings',
        loadComponent: () => import('./features/settings/settings').then((m) => m.SettingsComponent),
        title: 'Settings — Green 6G Simulator',
      },
    ],
  },
  { path: '**', redirectTo: 'login' },
];
