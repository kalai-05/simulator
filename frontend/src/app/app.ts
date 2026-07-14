import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { GlobalLoadingBarComponent } from './shared/components/global-loading-bar/global-loading-bar';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, GlobalLoadingBarComponent],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {}
