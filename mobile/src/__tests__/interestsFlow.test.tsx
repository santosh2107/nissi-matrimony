/**
 * @format
 */

import React from 'react';
import { Alert } from 'react-native';
import { AxiosError } from 'axios';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { AppButton, ChoiceChips, ProfileCardItem } from '../components';
import { InterestsNavigator } from '../navigation/InterestsNavigator';
import { BlockedMembersScreen } from '../screens/connections/BlockedMembersScreen';
import {
  apiClient,
  InterestItem,
  ProfileCard,
  PublicProfile,
  Relationship,
} from '../services/api';

const { act } = ReactTestRenderer;

const CARD: ProfileCard = {
  id: 'p-2',
  profile_id: 'NM100002',
  full_name: 'Asha Thomas',
  age: 27,
  height_cm: 163,
  marital_status: 'never_married',
  religion: 'Christian',
  mother_tongue: 'Malayalam',
  city: 'Kochi',
  state: 'Kerala',
  country: 'India',
  education: 'M.Sc. Nursing',
  occupation: 'Nurse',
  photo_url: null,
  active_recently: false,
  id_verified: false,
  is_new: false,
};

const RECEIVED: InterestItem = {
  id: 'i-1',
  direction: 'received',
  status: 'pending',
  created_at: '2026-12-20T10:00:00Z',
  responded_at: null,
  profile: CARD,
};

const DETAIL = {
  id: 'p-2',
  profile_id: 'NM100002',
  full_name: 'Asha Thomas',
  age: 27,
  hobbies: [],
  photos: [],
  active_recently: false,
  id_verified: false,
} as unknown as PublicProfile;

const NO_RELATION: Relationship = {
  interest: null,
  connection_id: null,
  shortlisted: false,
  note: null,
  can_send_interest: true,
  interest_blocked_by: null,
  interests_left_today: 9,
};

let app: ReactTestRenderer.ReactTestRenderer;
type Rendered = ReturnType<ReactTestRenderer.ReactTestRenderer['toJSON']>;

const screenText = () => {
  const parts: string[] = [];
  const walk = (node: Rendered | string): void => {
    if (!node) {
      return;
    }
    if (typeof node === 'string') {
      parts.push(node);
    } else if (Array.isArray(node)) {
      node.forEach(walk);
    } else {
      (node.children ?? []).forEach(walk);
    }
  };
  walk(app.toJSON());
  return parts.join('');
};

const page = (items: unknown[]) => ({
  data: { data: items, meta: { page: 1, page_size: 20, total: items.length } },
});

async function render(element: React.ReactElement) {
  await act(async () => {
    app = ReactTestRenderer.create(
      <NavigationContainer>{element}</NavigationContainer>,
    );
  });
}

function button(label: string) {
  const found = app.root
    .findAllByType(AppButton)
    .filter(node => node.props.label === label);
  expect(found.length).toBeGreaterThan(0);
  return found[found.length - 1];
}

async function press(label: string) {
  await act(async () => {
    await button(label).props.onPress();
  });
}

async function choose(chipsLabel: string, value: string) {
  const chips = app.root
    .findAllByType(ChoiceChips)
    .find(node => node.props.label === chipsLabel)!;
  await act(async () => chips.props.onChange(value));
}

beforeEach(() => {
  jest.useFakeTimers();
  jest.restoreAllMocks();
});

afterEach(async () => {
  await act(async () => app?.unmount());
  jest.useRealTimers();
});

test('received interests can be accepted, and each list loads', async () => {
  let received: InterestItem[] = [RECEIVED];
  const get = jest.spyOn(apiClient, 'get').mockImplementation(async path => {
    if (path === '/interests/received') {
      return page(received);
    }
    return page([]);
  });
  const patch = jest
    .spyOn(apiClient, 'patch')
    .mockImplementation(async (_path, body) => {
      received = [];
      return {
        data: {
          data: { ...RECEIVED, status: 'accepted', ...(body as object) },
        },
      };
    });
  await render(<InterestsNavigator />);

  expect(get).toHaveBeenCalledWith('/interests/received', {
    params: { page: 1, page_size: 20, status: 'pending' },
  });
  expect(screenText()).toContain('Asha Thomas');
  await press('Accept');
  expect(patch).toHaveBeenCalledWith('/interests/i-1', { action: 'accept' });
  expect(screenText()).toContain('You are now connected');
  expect(screenText()).toContain('No interests here');

  await choose('Status', 'rejected');
  expect(get).toHaveBeenLastCalledWith('/interests/received', {
    params: { page: 1, page_size: 20, status: 'rejected' },
  });
  expect(screenText()).toContain('Nothing with this status');
  await choose('Show', 'sent');
  expect(get).toHaveBeenLastCalledWith('/interests/sent', {
    params: { page: 1, page_size: 20, status: 'rejected' },
  });
  await choose('Show', 'connections');
  expect(get).toHaveBeenLastCalledWith('/connections', {
    params: { page: 1, page_size: 20 },
  });
  expect(screenText()).toContain('No connections yet');
  await choose('Show', 'shortlist');
  expect(get).toHaveBeenLastCalledWith('/shortlist', {
    params: { page: 1, page_size: 20 },
  });
  expect(screenText()).toContain('Only you can see your shortlist');
});

test('a list that fails to load can be retried', async () => {
  const get = jest
    .spyOn(apiClient, 'get')
    .mockRejectedValueOnce(new AxiosError('Network Error'))
    .mockResolvedValue(page([]));
  await render(<InterestsNavigator />);
  expect(screenText()).toContain('Could not load this list');
  await press('Try again');
  expect(get).toHaveBeenCalledTimes(2);
  expect(screenText()).toContain('No interests here');
});

test('a profile sends, withdraws and shortlists, then shows contact once connected', async () => {
  let relation: Relationship = NO_RELATION;
  jest.spyOn(apiClient, 'get').mockImplementation(async path => {
    if (path === '/interests/received') {
      return page([RECEIVED]);
    }
    if (path === '/profiles/p-2') {
      return { data: { data: DETAIL } };
    }
    if (path === '/profiles/p-2/relationship') {
      return { data: { data: relation } };
    }
    if (path === '/profiles/p-2/contact') {
      return { data: { data: { phone: '+919800000001', email: null } } };
    }
    throw new AxiosError('Network Error');
  });
  const post = jest.spyOn(apiClient, 'post').mockImplementation(async path => {
    if (path === '/interests') {
      relation = {
        ...relation,
        interest: { ...RECEIVED, direction: 'sent' },
        can_send_interest: false,
        interest_blocked_by: 'pending',
      };
    }
    if (path === '/shortlist') {
      relation = { ...relation, shortlisted: true };
    }
    return { data: {} };
  });
  jest.spyOn(apiClient, 'patch').mockImplementation(async () => {
    relation = { ...NO_RELATION, shortlisted: relation.shortlisted };
    return { data: { data: {} } };
  });
  await render(<InterestsNavigator />);
  await act(async () => app.root.findByType(ProfileCardItem).props.onPress());

  expect(screenText()).toContain('9 interests left today');
  await press('Send interest');
  expect(post).toHaveBeenCalledWith('/interests', { profile_id: 'p-2' });
  expect(screenText()).toContain('Waiting for a reply');
  await press('Withdraw interest');
  expect(screenText()).toContain('Interest withdrawn');
  expect(button('Send interest').props.disabled).toBe(false);

  await press('Shortlist');
  expect(post).toHaveBeenCalledWith('/shortlist', {
    profile_id: 'p-2',
    note: undefined,
  });
  expect(button('Remove from shortlist')).toBeTruthy();

  const remove = jest
    .spyOn(apiClient, 'delete')
    .mockResolvedValue({ data: {} });
  relation = { ...relation, connection_id: 'c-1' };
  await press('Remove from shortlist'); // Reloads the state too.
  expect(remove).toHaveBeenCalledWith('/shortlist/p-2');
  expect(screenText()).toContain('You are connected');
  await press('Show contact details');
  expect(screenText()).toContain('+919800000001');
});

test('blocking asks first, and a report can also block', async () => {
  jest.spyOn(apiClient, 'get').mockImplementation(async path => {
    if (path === '/interests/received') {
      return page([RECEIVED]);
    }
    if (path === '/profiles/p-2') {
      return { data: { data: DETAIL } };
    }
    if (path === '/profiles/p-2/relationship') {
      return {
        data: {
          data: {
            ...NO_RELATION,
            interest: RECEIVED,
            can_send_interest: false,
            interest_blocked_by: 'pending',
          },
        },
      };
    }
    if (path === '/reports/categories') {
      // Reasons come from the list staff manage, not from the app.
      return {
        data: {
          data: [
            {
              code: 'fake_profile',
              label: 'Fake profile',
              for_profiles: true,
              for_conversations: true,
            },
          ],
        },
      };
    }
    throw new AxiosError('Network Error');
  });
  const post = jest.spyOn(apiClient, 'post').mockResolvedValue({ data: {} });
  const alert = jest.spyOn(Alert, 'alert').mockImplementation(() => {});
  await render(<InterestsNavigator />);
  await act(async () => app.root.findByType(ProfileCardItem).props.onPress());

  expect(screenText()).toContain('Asha Thomas has sent you an interest');
  await press('Block');
  expect(alert).toHaveBeenCalledWith(
    'Block Asha Thomas?',
    expect.any(String),
    expect.any(Array),
  );
  expect(post).not.toHaveBeenCalledWith('/blocks/p-2');

  await press('Report');
  expect(screenText()).toContain('Fake profile');
  await press('Send report');
  expect(screenText()).toContain('Choose a reason');
  await choose('Reason', 'fake_profile');
  await press('Send report');
  expect(post).toHaveBeenCalledWith('/reports', {
    profile_id: 'p-2',
    reason: 'fake_profile',
    details: null,
    block: false,
  });
  expect(screenText()).toContain('Our team will review your report');

  const confirm = alert.mock.calls[0][2]!.find(
    option => option.text === 'Block',
  )!;
  await act(async () => {
    await confirm.onPress!();
  });
  expect(post).toHaveBeenLastCalledWith('/blocks/p-2');
  // Blocked profiles close and the list shows again.
  expect(screenText()).toContain('Interests');
  expect(screenText()).not.toContain('has sent you an interest');
});

test('blocked members can be unblocked', async () => {
  let blocked = [
    {
      id: 'p-2',
      profile_id: 'NM100002',
      full_name: 'Asha Thomas',
      blocked_at: '2026-12-20T10:00:00Z',
    },
  ];
  jest
    .spyOn(apiClient, 'get')
    .mockImplementation(async () => ({ data: { data: blocked } }));
  const remove = jest
    .spyOn(apiClient, 'delete')
    .mockImplementation(async () => {
      blocked = [];
      return { data: {} };
    });
  await render(<BlockedMembersScreen />);
  expect(screenText()).toContain('NM100002');
  await press('Unblock');
  expect(remove).toHaveBeenCalledWith('/blocks/p-2');
  expect(screenText()).toContain('Asha Thomas is unblocked');
  expect(screenText()).toContain('No blocked members');
});
