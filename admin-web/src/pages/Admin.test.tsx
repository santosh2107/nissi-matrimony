import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { StaffAuthContext } from '../auth/useStaffAuth';
import { apiClient } from '../services/api';
import { Campaigns } from './campaigns/Campaigns';
import { Templates } from './campaigns/Templates';
import { Banners } from './content/Banners';
import { Exports } from './exports/Exports';
import { MemberDetail } from './members/MemberDetail';
import { Members } from './members/Members';
import { Settings } from './settings/Settings';
import { Staff } from './staff/Staff';
import { Route, Routes } from 'react-router-dom';

const envelope = (data: unknown, meta?: object) => ({
  data: { success: true, data, error: null, meta },
});

function asStaff(roles: string[], children: React.ReactNode, path = '/') {
  return (
    <StaffAuthContext.Provider
      value={{
        state: { status: 'signedIn', user: { id: 'me', email: 'me@example.com', roles } },
        signIn: vi.fn(),
        signOut: vi.fn(),
      }}>
      <MemoryRouter initialEntries={[path]}>{children}</MemoryRouter>
    </StaffAuthContext.Provider>
  );
}

const USER = {
  id: 'u-1',
  email: 'asha@example.com',
  phone: null,
  status: 'active',
  roles: ['member'],
  gender: 'female',
  profile_id: 'NM1001',
  full_name: 'Asha Thomas',
  profile_status: 'approved',
  premium: true,
  id_verified: false,
  last_active_at: null,
  created_at: '2026-12-01T00:00:00Z',
};

const DETAIL = {
  ...USER,
  profile_uuid: 'p-1',
  plan_name: 'Gold',
  plan_ends_at: '2027-01-01T00:00:00Z',
  open_reports_against: 2,
  payments: 1,
};

/** Opens a confirm dialog by its button and presses its confirm button. */
async function confirm(label: string, confirmText = 'Confirm') {
  fireEvent.click(screen.getByRole('button', { name: label }));
  const dialog = await screen.findByRole('dialog');
  fireEvent.click(within(dialog).getByRole('button', { name: confirmText }));
  return dialog;
}

describe('admin portal pages', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('searches members on the server with the chosen filters', async () => {
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue(envelope([USER], { page: 1, page_size: 20, total: 1 }));
    render(asStaff(['support_staff'], <Members />));

    expect(await screen.findByText('NM1001')).toBeInTheDocument();
    expect(screen.getByText(/Asha Thomas · Premium/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Search'), { target: { value: ' asha ' } });
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'suspended' } });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    await vi.waitFor(() =>
      expect(get).toHaveBeenLastCalledWith('/admin/users', {
        params: { q: 'asha', status: 'suspended', kind: 'member', page: 1, page_size: 20 },
      }),
    );
  });

  it('shows an empty state when nothing matches', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope([], { total: 0 }));
    render(asStaff(['support_staff'], <Members />));
    expect(await screen.findByText('No accounts match.')).toBeInTheDocument();
  });

  it('asks for a reason and a confirmation before suspending a member', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(DETAIL));
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(envelope(null));
    render(
      asStaff(
        ['support_staff'],
        <Routes>
          <Route path="/members/:id" element={<MemberDetail />} />
        </Routes>,
        '/members/u-1',
      ),
    );
    expect(await screen.findByText('Gold until', { exact: false })).toBeInTheDocument();
    const dialog = await confirm('Suspend member');
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(/reason/);
    expect(post).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));

    fireEvent.change(screen.getByLabelText(/Reason/), { target: { value: 'Abusive messages' } });
    await confirm('Suspend member');
    await vi.waitFor(() =>
      expect(post).toHaveBeenCalledWith('/admin/members/u-1/suspend', { reason: 'Abusive messages' }),
    );
  });

  it('verification staff see member details but cannot moderate', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(DETAIL));
    render(
      asStaff(
        ['verification_staff'],
        <Routes>
          <Route path="/members/:id" element={<MemberDetail />} />
        </Routes>,
        '/members/u-1',
      ),
    );
    expect(await screen.findByText('Open the profile review')).toBeInTheDocument();
    expect(screen.queryByText('Moderation')).toBeNull();
  });

  it('creates staff and never lets you change your own account', async () => {
    const staff = [
      { id: 'me', email: 'me@example.com', roles: ['super_admin'], status: 'active', last_active_at: null, created_at: '2026-12-01T00:00:00Z' },
      { id: 's-2', email: 'agent@example.com', roles: ['support_staff'], status: 'active', last_active_at: null, created_at: '2026-12-01T00:00:00Z' },
    ];
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(staff));
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(envelope(staff[1]));
    render(asStaff(['super_admin'], <Staff />));

    expect(await screen.findByText(/Another super admin must change your own account/)).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Deactivate account' })).toHaveLength(1);
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'new@example.com' } });
    fireEvent.change(screen.getByLabelText(/First password/), { target: { value: 'Welcome123' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }));
    await vi.waitFor(() =>
      expect(post).toHaveBeenCalledWith('/admin/staff', {
        email: 'new@example.com',
        password: 'Welcome123',
        roles: ['support_staff'],
      }),
    );
  });

  it('saves only changed settings after a confirmation', async () => {
    const settings = [
      { key: 'match_daily_count', group: 'matching', label: 'Daily matches', type: 'int', value: 10, default: 10, minimum: 1, maximum: 50, max_length: null, changed: false, public: false },
      { key: 'banners_enabled', group: 'features', label: 'Show banners', type: 'bool', value: true, default: true, minimum: null, maximum: null, max_length: null, changed: false, public: true },
    ];
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(settings));
    const patch = vi.spyOn(apiClient, 'patch').mockResolvedValue(envelope(settings));
    render(asStaff(['super_admin'], <Settings />));

    const daily = await screen.findByLabelText(/Daily matches/);
    expect(screen.getByRole('button', { name: 'Save settings' })).toBeDisabled();
    fireEvent.change(daily, { target: { value: '7' } });
    fireEvent.click(screen.getByLabelText('Show banners'));
    await confirm('Save settings');
    await vi.waitFor(() =>
      expect(patch).toHaveBeenCalledWith('/admin/settings', {
        values: { match_daily_count: 7, banners_enabled: false },
      }),
    );
  });

  it('offers only the exports the role allows', () => {
    const { unmount } = render(asStaff(['finance_staff'], <Exports />));
    expect(screen.getByText('Payments')).toBeInTheDocument();
    expect(screen.queryByText('Members')).toBeNull();
    expect(screen.queryByText('Audit log')).toBeNull();
    unmount();

    render(asStaff(['verification_staff'], <Exports />));
    expect(screen.getByText('Your role has no exports.')).toBeInTheDocument();
  });

  it('shows an export refusal from the server', async () => {
    const refusal = Object.assign(new Error('Request failed'), {
      isAxiosError: true,
      response: {
        status: 403,
        data: new Blob([
          JSON.stringify({ success: false, data: null, error: { code: 'FORBIDDEN', message: 'Not allowed' } }),
        ]),
      },
    });
    vi.spyOn(apiClient, 'get').mockRejectedValue(refusal);
    render(asStaff(['support_staff'], <Exports />));
    fireEvent.click(screen.getAllByRole('button', { name: 'Download CSV' })[0]);
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });

  it('removes a banner only after confirming', async () => {
    const banner = {
      id: 'b-1',
      title: 'Festive offer',
      body: 'Save on Gold',
      link: null,
      link_label: null,
      audience: 'all',
      tone: 'promo',
      placement: 'home',
      starts_at: '2026-12-20T00:00:00Z',
      ends_at: null,
      is_active: true,
      sort_order: 0,
      state: 'live',
      updated_at: '2026-12-20T00:00:00Z',
    };
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope([banner]));
    const remove = vi.spyOn(apiClient, 'delete').mockResolvedValue(envelope(null));
    render(asStaff(['support_staff'], <Banners />));

    expect(await screen.findByText('Festive offer')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Delete banner' }));
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Cancel' }));
    expect(remove).not.toHaveBeenCalled();
    await confirm('Delete banner');
    await vi.waitFor(() => expect(remove).toHaveBeenCalledWith('/admin/banners/b-1'));
  });

  it('sends a campaign to the chosen segment', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope([], { total: 0 }));
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(envelope({ members: 3 }));
    render(asStaff(['support_staff'], <Campaigns />));

    expect(await screen.findByText('No campaigns yet.')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Meet-up' } });
    fireEvent.change(screen.getByLabelText('Message'), { target: { value: 'Join us on Friday' } });
    fireEvent.change(screen.getByLabelText('Gender'), { target: { value: 'female' } });
    fireEvent.change(screen.getByLabelText(/States/), { target: { value: 'Kerala, Goa' } });
    await confirm('Send announcement', 'Send');
    await vi.waitFor(() =>
      expect(post).toHaveBeenCalledWith('/admin/campaigns', {
        title: 'Meet-up',
        body: 'Join us on Friday',
        link: '',
        segment: { gender: 'female', membership: 'any', active_within_days: null, states: ['Kerala', 'Goa'] },
        scheduled_at: null,
      }),
    );
  });

  it('rewords a notice and lists its placeholders', async () => {
    const template = {
      kind: 'subscription_expiring',
      title: 'Membership ending soon',
      body: 'Ends in {days} day(s).',
      deep_link: 'premium',
      is_active: true,
      placeholders: ['days'],
      updated_at: '2026-12-20T00:00:00Z',
    };
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope([template]));
    const patch = vi.spyOn(apiClient, 'patch').mockResolvedValue(envelope(template));
    render(asStaff(['support_staff'], <Templates />));

    expect(await screen.findByText(/Placeholders: \{days\}/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Text'), { target: { value: 'Only {days} day(s) left.' } });
    await confirm('Save wording');
    await vi.waitFor(() =>
      expect(patch).toHaveBeenCalledWith('/admin/notification-templates/subscription_expiring', {
        title: 'Membership ending soon',
        body: 'Only {days} day(s) left.',
        is_active: true,
      }),
    );
  });
});
