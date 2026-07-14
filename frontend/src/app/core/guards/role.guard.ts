import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { UserRole } from '../models/user.model';
import { AuthService } from '../services/auth.service';

/**
 * Route-level counterpart to the backend's `require_roles()` dependency
 * (app/api/v1/deps.py) — same shape, same intent: gate a whole route to a
 * set of roles. Every current route is reachable by any authenticated
 * user, with role-gated *actions within* a page hidden via
 * AuthService.hasRole() in the template (Base Stations' create/delete
 * buttons, Settings' user-management panel) and independently re-enforced
 * by the backend's own RBAC on each endpoint — so no route in this app is
 * exclusively admin-only today. This factory exists so the moment one is
 * (e.g. a dedicated /admin section), protecting it is
 * `canActivate: [roleGuard('admin')]`, not a new guard to design.
 */
export function roleGuard(...allowedRoles: UserRole[]): CanActivateFn {
  return () => {
    const auth = inject(AuthService);
    const router = inject(Router);

    if (auth.hasRole(...allowedRoles)) {
      return true;
    }
    return router.createUrlTree(['/dashboard']);
  };
}
