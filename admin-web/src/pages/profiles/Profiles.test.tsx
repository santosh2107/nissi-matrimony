import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { apiClient } from '../../services/api';
import { ProfileQueue } from './ProfileQueue';
import { ProfileReview } from './ProfileReview';

const ITEM = {
  id: 'p-1',
  profile_id: 'NM100001',
  status: 'pending_approval',
  full_name: 'Asha Thomas',
  age: 28,
  gender: 'female',
  city: 'Kochi',
  thumbnail_url: '/media/photos/ph-1/thumbnail?viewer=s&expires=1&signature=x',
  submitted_at: '2026-12-22T00:00:00Z',
};

const PROFILE = {
  ...ITEM,
  rejection_reason: null,
  completion: 80,
  profile_created_by: 'self',
  marital_status: 'never_married',
  height_cm: 162,
  mother_tongue: 'Malayalam',
  religion: null,
  community: null,
  country: 'India',
  state: 'Kerala',
  about_me: 'I teach mathematics.',
  education: { degree: 'M.Sc.', institution: null },
  profession: { occupation: 'Teacher', company: null, income_range: null },
  family: {},
  lifestyle: { hobbies: ['Music'] },
  photos: [
    {
      id: 'ph-1',
      is_primary: true,
      status: 'pending',
      width: 800,
      height: 600,
      url: '/media/photos/ph-1/full?viewer=s&expires=1&signature=x',
    },
  ],
  status_history: [
    {
      from_status: 'draft',
      to_status: 'pending_approval',
      reason: null,
      created_at: '2026-12-22T00:00:00Z',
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
        <Route path="/profiles" element={<ProfileQueue />} />
        <Route path="/profiles/:id" element={<ProfileReview />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('profile approval', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('lists waiting profiles with their photo and pages', async () => {
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue(envelope([ITEM], { page: 1, page_size: 20, total: 1 }));
    renderAt('/profiles');

    expect(await screen.findByText('NM100001')).toHaveAttribute('href', '/profiles/p-1');
    expect(screen.getByText('Page 1 of 1 (1 profiles)')).toBeInTheDocument();
    expect(document.querySelector('img')?.getAttribute('src')).toContain(
      '/api/v1/media/photos/ph-1/thumbnail',
    );
    expect(get).toHaveBeenCalledWith('/admin/profiles', {
      params: { status: 'pending_approval', page: 1, page_size: 20 },
    });

    fireEvent.click(screen.getByRole('tab', { name: 'Rejected' }));
    await screen.findByText('NM100001');
    expect(get).toHaveBeenLastCalledWith('/admin/profiles', {
      params: { status: 'rejected', page: 1, page_size: 20 },
    });
  });

  it('shows an empty queue and a failure with retry', async () => {
    vi.spyOn(apiClient, 'get')
      .mockRejectedValueOnce(new Error('Request failed'))
      .mockResolvedValue(envelope([], { page: 1, page_size: 20, total: 0 }));
    renderAt('/profiles');

    fireEvent.click(await screen.findByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('No profiles here.')).toBeInTheDocument();
  });

  it('approves a waiting profile', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(PROFILE));
    const post = vi
      .spyOn(apiClient, 'post')
      .mockResolvedValue(envelope({ ...PROFILE, status: 'approved' }));
    renderAt('/profiles/p-1');

    fireEvent.click(await screen.findByRole('button', { name: 'Approve profile and photos' }));
    expect(await screen.findByText('Approved')).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith('/admin/profiles/p-1/approve');
    expect(screen.queryByRole('region', { name: 'Decision' })).not.toBeInTheDocument();
  });

  it('needs a reason to reject, and shows a refusal', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(PROFILE));
    const post = vi.spyOn(apiClient, 'post').mockRejectedValue({
      isAxiosError: true,
      response: {
        data: { error: { code: 'FORBIDDEN', message: 'You do not have permission to do this' } },
      },
    });
    renderAt('/profiles/p-1');

    const reject = await screen.findByRole('button', { name: 'Reject' });
    expect(reject).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Reason for rejection/), {
      target: { value: 'Please remove the phone number' },
    });
    fireEvent.click(reject);

    expect(post).toHaveBeenCalledWith('/admin/profiles/p-1/reject', {
      reason: 'Please remove the phone number',
    });
    expect(await screen.findByRole('alert')).toHaveTextContent(
      /permission|Request failed|Unknown/,
    );
  });
});
