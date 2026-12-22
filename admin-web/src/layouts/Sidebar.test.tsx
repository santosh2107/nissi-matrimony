import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { RequireRole } from '../auth/RequireRole';
import { MODERATOR_ROLES } from '../auth/roles';
import { StaffAuthContext } from '../auth/useStaffAuth';
import { Sidebar } from './Sidebar';

function withRoles(roles: string[], children: React.ReactNode, path = '/') {
  return (
    <StaffAuthContext.Provider
      value={{
        state: { status: 'signedIn', user: { id: 's', email: 's@example.com', roles } },
        signIn: vi.fn(),
        signOut: vi.fn(),
      }}>
      <MemoryRouter initialEntries={[path]}>{children}</MemoryRouter>
    </StaffAuthContext.Provider>
  );
}

const links = () => screen.getAllByRole('link').map(link => link.textContent);

describe('role-based navigation', () => {
  it('shows each role only its own pages', () => {
    const { unmount } = render(
      withRoles(['verification_staff'], <Sidebar isOpen onNavigate={() => {}} />),
    );
    expect(links()).toEqual(['Dashboard', 'Members', 'Profiles', 'Verification']);
    unmount();

    const support = render(withRoles(['support_staff'], <Sidebar isOpen onNavigate={() => {}} />));
    expect(links()).toEqual([
      'Dashboard',
      'Members',
      'Reports',
      'Banners',
      'App pages',
      'Campaigns',
      'Notice wording',
      'Exports',
    ]);
    support.unmount();

    render(withRoles(['finance_staff'], <Sidebar isOpen onNavigate={() => {}} />));
    expect(links()).toEqual(['Dashboard', 'Members', 'Plans', 'Payments', 'Coupons', 'Exports']);
  });

  it('a super admin sees everything, including the audit log', () => {
    render(withRoles(['super_admin'], <Sidebar isOpen onNavigate={() => {}} />));
    expect(links()).toContain('Audit log');
    expect(links()).toContain('Reports');
    expect(links()).toContain('Verification');
    for (const page of ['Staff', 'Settings', 'Master data', 'Exports', 'Campaigns']) {
      expect(links()).toContain(page);
    }
  });

  it('a page outside the role says so', () => {
    render(
      withRoles(
        ['verification_staff'],
        <Routes>
          <Route element={<RequireRole roles={MODERATOR_ROLES} />}>
            <Route path="/reports" element={<p>Reports page</p>} />
          </Route>
        </Routes>,
        '/reports',
      ),
    );
    expect(screen.getByText('No access')).toBeInTheDocument();
    expect(screen.queryByText('Reports page')).toBeNull();
  });
});
