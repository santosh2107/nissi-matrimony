import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import App from './App';
import { apiClient, authClient } from './services/api';

const SESSION = {
  data: {
    success: true,
    data: {
      access_token: 'access',
      user: { id: '1', email: 'admin@example.com', roles: ['super_admin'] },
    },
    error: null,
  },
};

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe('staff sign-in', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('returns to the requested page after sign-in, then signs out', async () => {
    const post = vi
      .spyOn(authClient, 'post')
      .mockRejectedValueOnce(new Error('no cookie'))
      .mockResolvedValueOnce(SESSION);
    vi.spyOn(apiClient, 'post').mockResolvedValueOnce({ data: {} });
    renderAt('/settings');

    fireEvent.change(await screen.findByLabelText('Email'), {
      target: { value: 'admin@example.com' },
    });
    expect(screen.queryByText('Admin Panel')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'Sunrise2026' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(
      await screen.findByRole('heading', { name: 'Settings' }),
    ).toBeInTheDocument();
    expect(post).toHaveBeenLastCalledWith('/auth/staff/login', {
      identifier: 'admin@example.com',
      password: 'Sunrise2026',
    });

    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(await screen.findByLabelText('Password')).toBeInTheDocument();
  });

  it('restores the session from the cookie', async () => {
    vi.spyOn(authClient, 'post').mockResolvedValueOnce(SESSION);
    renderAt('/settings');
    expect(await screen.findByText('admin@example.com')).toBeInTheDocument();
  });

  it('shows why sign-in failed', async () => {
    vi.spyOn(authClient, 'post').mockRejectedValue(
      new Error('Incorrect sign-in details'),
    );
    renderAt('/login');
    fireEvent.change(await screen.findByLabelText('Email'), {
      target: { value: 'admin@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'x' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Incorrect sign-in details',
    );
  });
});
