import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Dashboard } from './Dashboard';
import { apiClient } from '../services/api';

const envelope = (data: unknown) => ({ data: { success: true, data, error: null } });

const FIGURES = {
  window_days: 30,
  members: { total: 120, active: 80, new: 12, premium: 9 },
  profiles: { approved: 100, pending: 4 },
  pending_verifications: null,
  open_reports: 3,
  revenue: null,
  permissions: ['dashboard.view', 'reports.manage'],
};

function mockApi(figures: unknown) {
  return vi.spyOn(apiClient, 'get').mockImplementation(async (url: string) => {
    if (url === '/admin/dashboard') {
      return envelope(figures);
    }
    return envelope({ database: 'up', cache: 'up' });
  });
}

describe('Dashboard', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows live figures and backend health', async () => {
    mockApi(FIGURES);
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );

    expect(screen.getByText('Checking backend health…')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/Database: up/)).toBeInTheDocument());
    expect(await screen.findByText('120')).toBeInTheDocument();
    expect(screen.getByText('Open reports')).toBeInTheDocument();
    // Sections the API leaves out are not shown.
    expect(screen.queryByText('Revenue')).toBeNull();
    expect(screen.queryByText('ID checks waiting')).toBeNull();
  });

  it('shows revenue to a role that may see it', async () => {
    mockApi({
      ...FIGURES,
      open_reports: null,
      revenue: { currency: 'INR', recent_paise: 49900, total_paise: 99800, refunded_paise: 0 },
    });
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Revenue')).toBeInTheDocument();
    expect(screen.getByText('₹499.00')).toBeInTheDocument();
    expect(screen.queryByText('Open reports')).toBeNull();
  });

  it('offers a retry when the figures fail to load', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValue(new Error('Network down'));
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Try again')).toBeInTheDocument();
  });
});
