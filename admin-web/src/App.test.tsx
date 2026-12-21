import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import App from './App';

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe('protected routes', () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('sends a visitor without a session to the login page', () => {
    vi.stubEnv('VITE_DEV_AUTH_BYPASS', '');
    renderAt('/settings');
    expect(screen.getByText(/Staff sign-in/)).toBeInTheDocument();
    expect(screen.queryByText('Admin Panel')).not.toBeInTheDocument();
  });

  it('opens the portal in development when the bypass is on', () => {
    vi.stubEnv('DEV', true);
    vi.stubEnv('VITE_DEV_AUTH_BYPASS', 'true');
    renderAt('/settings');
    expect(screen.getByText('Admin Panel')).toBeInTheDocument();
  });

  it('ignores the bypass outside development', () => {
    vi.stubEnv('DEV', false);
    vi.stubEnv('VITE_DEV_AUTH_BYPASS', 'true');
    renderAt('/settings');
    expect(screen.getByText(/Staff sign-in/)).toBeInTheDocument();
  });
});
