import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { apiClient } from '../../services/api';
import { ReportQueue } from './ReportQueue';
import { ReportReview } from './ReportReview';

const member = (name: string, id: string) => ({
  user_id: id,
  profile_id: `NM${id}`,
  full_name: name,
  status: 'active',
});

const ITEM = {
  id: 'r-1',
  kind: 'conversation',
  category: { code: 'scam', label: 'Scam or asking for money' },
  details: 'Asked for money',
  status: 'open',
  created_at: '2026-12-22T00:00:00Z',
  reporter: member('Asha Thomas', '1'),
  reported: member('Rahul Mathew', '2'),
  assigned: false,
  assigned_to_me: false,
  open_reporters: 3,
  flagged: true,
};

const DETAIL = {
  ...ITEM,
  conversation_id: 'c-1',
  resolution: null,
  resolution_note: null,
  handled_at: null,
  member_history: [],
};

const envelope = (data: unknown, meta?: object) => ({
  data: { success: true, data, error: null, meta },
});

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/reports" element={<ReportQueue />} />
        <Route path="/reports/:kind/:id" element={<ReportReview />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('reports', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('lists open reports by kind and marks flagged members', async () => {
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue(envelope([], { page: 1, page_size: 20, total: 0 }));
    renderAt('/reports');
    expect(await screen.findByText('No reports here.')).toBeInTheDocument();
    expect(get).toHaveBeenLastCalledWith('/admin/reports', {
      params: { kind: 'profile', status: 'open', page: 1, page_size: 20 },
    });

    get.mockResolvedValueOnce(envelope([ITEM], { page: 1, page_size: 20, total: 1 }));
    fireEvent.click(screen.getByRole('tab', { name: 'Conversation reports' }));
    expect(await screen.findByText('Rahul Mathew')).toBeInTheDocument();
    expect(screen.getByText(/Flagged/)).toBeInTheDocument();
  });

  it('reads messages only when asked, then suspends with a note', async () => {
    const get = vi.spyOn(apiClient, 'get').mockImplementation(async path => {
      if (path === '/admin/reports/conversation/r-1/messages') {
        return envelope([
          {
            seq: 1,
            from_reporter: false,
            kind: 'text',
            body: 'Send me money',
            has_attachment: false,
            created_at: '2026-12-22T00:00:00Z',
          },
        ]);
      }
      return envelope(DETAIL);
    });
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(
      envelope({
        ...DETAIL,
        status: 'resolved',
        resolution: 'suspend',
        resolution_note: 'Asked members for money',
        handled_at: '2026-12-22T01:00:00Z',
        reported: { ...DETAIL.reported, status: 'suspended' },
      }),
    );
    renderAt('/reports/conversation/r-1');

    expect(await screen.findByText(/Asked for money/)).toBeInTheDocument();
    expect(get).not.toHaveBeenCalledWith('/admin/reports/conversation/r-1/messages');
    fireEvent.click(screen.getByRole('button', { name: 'Show recent messages' }));
    expect(await screen.findByText(/Send me money/)).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText('Suspend the member'));
    const save = screen.getByRole('button', { name: 'Save decision' });
    expect(save).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Note/), {
      target: { value: 'Asked members for money' },
    });
    fireEvent.click(save);
    expect(await screen.findByText(/Suspend the member on/)).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith('/admin/reports/conversation/r-1/resolve', {
      resolution: 'suspend',
      note: 'Asked members for money',
    });
    expect(screen.getByRole('button', { name: 'Reinstate member' })).toBeInTheDocument();
  });
});
