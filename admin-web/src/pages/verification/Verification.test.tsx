import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { apiClient } from '../../services/api';
import { VerificationQueue } from './VerificationQueue';
import { VerificationReview } from './VerificationReview';

const ITEM = {
  id: 'v-1',
  document_type: 'driving_licence',
  status: 'pending',
  submitted_at: '2026-12-22T00:00:00Z',
  member: {
    user_id: 'u-1',
    profile_id: 'NM100001',
    full_name: 'Asha Thomas',
    phone_verified: true,
    email_verified: false,
    status: 'active',
  },
  assigned_to_me: false,
  assigned: false,
};

const REVIEW = {
  ...ITEM,
  rejection_reason: null,
  reviewed_at: null,
  documents: [
    {
      id: 'd-1',
      side: 'front',
      content_type: 'image/jpeg',
      url: '/admin/verification/documents/d-1?viewer=s&expires=1&signature=x',
    },
    {
      id: 'd-2',
      side: 'back',
      content_type: 'application/pdf',
      url: '/admin/verification/documents/d-2?viewer=s&expires=1&signature=y',
    },
  ],
  documents_purged_at: null,
  previous_requests: [
    {
      id: 'v-0',
      document_type: 'passport',
      status: 'rejected',
      rejection_reason: 'Blurred photo',
      submitted_at: '2026-12-01T00:00:00Z',
    },
  ],
};

const envelope = (data: unknown, meta?: object) => ({
  data: { success: true, data, error: null, meta },
});

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/verification" element={<VerificationQueue />} />
        <Route path="/verification/:id" element={<VerificationReview />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('identity verification', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('lists waiting requests and switches status', async () => {
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue(envelope([ITEM], { page: 1, page_size: 20, total: 1 }));
    renderAt('/verification');
    expect(await screen.findByText('Asha Thomas')).toBeInTheDocument();
    expect(screen.getByText('Driving licence')).toBeInTheDocument();
    expect(get).toHaveBeenCalledWith('/admin/verification', {
      params: { status: 'pending', page: 1, page_size: 20 },
    });

    get.mockResolvedValueOnce(envelope([], { page: 1, page_size: 20, total: 0 }));
    fireEvent.click(screen.getByRole('tab', { name: 'Rejected' }));
    expect(await screen.findByText('No requests here.')).toBeInTheDocument();
  });

  it('shows the documents through signed links and rejects with a reason', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(REVIEW));
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(
      envelope({ ...REVIEW, status: 'rejected', rejection_reason: 'Name does not match' }),
    );
    renderAt('/verification/v-1');

    const image = await screen.findByAltText('Document front');
    expect(image.getAttribute('src')).toContain('/admin/verification/documents/d-1');
    expect(screen.getByText('Open PDF (back)')).toBeInTheDocument();
    expect(screen.getByText(/Blurred photo/)).toBeInTheDocument();

    const reject = screen.getByRole('button', { name: 'Reject' });
    expect(reject).toBeDisabled();
    fireEvent.change(screen.getByRole('textbox'), {
      target: { value: 'Name does not match' },
    });
    fireEvent.click(reject);
    expect(await screen.findByText(/Rejection reason: Name does not match/)).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith('/admin/verification/v-1/reject', {
      reason: 'Name does not match',
    });
    expect(screen.queryByRole('button', { name: 'Approve identity' })).toBeNull();
  });

  it('says when documents were deleted', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(
      envelope({
        ...REVIEW,
        status: 'approved',
        documents: [],
        documents_purged_at: '2026-12-22T00:00:00Z',
      }),
    );
    renderAt('/verification/v-1');
    expect(await screen.findByText(/Deleted under the retention rules/)).toBeInTheDocument();
  });
});
