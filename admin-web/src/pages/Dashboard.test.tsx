import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { Dashboard } from './Dashboard';
import { apiClient } from '../services/api';

describe('Dashboard', () => {
  it('shows backend health once the request resolves', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({
      data: {
        success: true,
        data: { database: 'up', cache: 'up' },
        error: null,
      },
    });

    render(<Dashboard />);

    expect(screen.getByText('Checking backend health…')).toBeInTheDocument();

    await waitFor(() =>
      expect(screen.getByText(/Database: up/)).toBeInTheDocument(),
    );
  });
});
