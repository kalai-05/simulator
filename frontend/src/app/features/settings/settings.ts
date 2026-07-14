import { NgClass } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';

import { User, UserRole } from '../../core/models/user.model';
import { AuthService } from '../../core/services/auth.service';
import { NotificationService } from '../../core/services/notification.service';
import { UserService } from '../../core/services/user.service';
import { ConfirmDialogComponent, ConfirmDialogData } from '../../shared/components/confirm-dialog/confirm-dialog';

const ROLES: UserRole[] = ['admin', 'researcher', 'viewer'];

@Component({
  selector: 'app-settings',
  standalone: true,
  imports: [
    NgClass,
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatSlideToggleModule,
    MatTableModule,
    MatIconModule,
    MatDialogModule,
    MatTooltipModule,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './settings.html',
  styleUrl: './settings.scss',
})
export class SettingsComponent {
  protected readonly auth = inject(AuthService);
  protected readonly userService = inject(UserService);
  private readonly fb = inject(FormBuilder);
  private readonly notification = inject(NotificationService);
  private readonly dialog = inject(MatDialog);

  protected readonly roles = ROLES;
  protected readonly savingProfile = signal(false);
  protected readonly displayedColumns = ['email', 'full_name', 'role', 'is_active', 'actions'];

  protected readonly profileForm = this.fb.nonNullable.group({
    full_name: [this.auth.currentUser()?.full_name ?? '', [Validators.maxLength(150)]],
  });

  constructor() {
    this.auth.fetchCurrentUser().subscribe((user) => {
      this.profileForm.patchValue({ full_name: user.full_name ?? '' });
      if (this.auth.hasRole('admin')) {
        this.userService.list(0, 100).subscribe();
      }
    });
  }

  protected isAdmin(): boolean {
    return this.auth.hasRole('admin');
  }

  protected saveProfile(): void {
    const currentUser = this.auth.currentUser();
    if (!currentUser || this.profileForm.invalid) {
      return;
    }
    this.savingProfile.set(true);
    const { full_name } = this.profileForm.getRawValue();

    this.userService.update(currentUser.id, { full_name: full_name || null }).subscribe({
      next: () => {
        this.savingProfile.set(false);
        this.notification.success('Profile updated.');
        this.auth.fetchCurrentUser().subscribe();
      },
      error: () => this.savingProfile.set(false),
    });
  }

  protected changeRole(user: User, role: UserRole): void {
    this.userService.update(user.id, { role }).subscribe({
      next: () => this.notification.success(`${user.email} is now ${role}.`),
      error: () => {},
    });
  }

  protected confirmDeactivate(user: User): void {
    const ref = this.dialog.open<ConfirmDialogComponent, ConfirmDialogData, boolean>(ConfirmDialogComponent, {
      width: '420px',
      data: {
        title: 'Deactivate user?',
        message: `${user.email} will no longer be able to sign in.`,
        confirmLabel: 'Deactivate',
        destructive: true,
      },
    });

    ref.afterClosed().subscribe((confirmed) => {
      if (!confirmed) {
        return;
      }
      this.userService.deactivate(user.id).subscribe({
        next: () => this.notification.success('User deactivated.'),
        error: () => {},
      });
    });
  }
}
