/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { AppButton, Checkbox } from '../components';
import { DashboardScreen } from '../screens/home/DashboardScreen';
import {
  NotificationsScreen,
  timeAgo,
} from '../screens/home/NotificationsScreen';
import { NotificationSettingsScreen } from '../screens/profile/NotificationSettingsScreen';
import {
  apiClient,
  AppNotification,
  Dashboard,
  NotificationPreference,
} from '../services/api';

const { act } = ReactTestRenderer;

const DASHBOARD: Dashboard = {
  profile: {
    has_profile: true,
    profile_id: 'NM1001',
    status: 'approved',
    completion: 80,
  },
  matches: { recommended: 12, new: 3 },
  interests: { received_pending: 2, sent_pending: 1 },
  connections: 4,
  shortlisted: 5,
  profile_views: 7,
  profile_views_days: 30,
  unread_messages: 6,
  unread_notifications: 2,
  membership: {
    entitlements: {
      premium: true,
      advanced_search: true,
      visibility_boost: true,
      chat: true,
      contact_access: true,
      interests_per_day: 0,
    },
    current: [
      {
        id: 'sub-1',
        plan_name: 'Gold',
        duration_months: 3,
        status: 'active',
        state: 'active',
        starts_at: '2026-12-22T12:01:00Z',
        ends_at: '2027-03-22T12:01:00Z',
        ended_at: null,
      },
    ],
  },
  verification: {
    phone_verified: true,
    email_verified: false,
    id_verified: false,
    id_status: 'pending',
  },
};

const NOTICES: AppNotification[] = [
  {
    id: 'n-1',
    kind: 'interest_received',
    title: 'New interest',
    body: 'A member has sent you an interest. Open the app to see who.',
    deep_link: 'interests/received',
    read: false,
    created_at: new Date(Date.now() - 5 * 60000).toISOString(),
  },
  {
    id: 'n-2',
    kind: 'new_matches',
    title: 'New matches for you',
    body: 'Your daily matches are ready.',
    deep_link: 'matches',
    read: false,
    created_at: new Date(Date.now() - 3 * 3600000).toISOString(),
  },
];

const PREFERENCES: NotificationPreference[] = [
  { kind: 'interest_received', in_app: true, push: true, email: false },
  { kind: 'payment_received', in_app: true, push: true, email: true },
];

type Routes = {
  Dashboard: undefined;
  Notifications: undefined;
  Matches: undefined;
  Settings: undefined;
};
const Stack = createNativeStackNavigator<Routes>();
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
// Pressable is a memo component, so search by props instead of by type.
const pressables = () =>
  app.root.findAll(
    node =>
      typeof node.type !== 'string' &&
      typeof node.props.onPress === 'function' &&
      typeof node.props.accessibilityLabel === 'string',
  );
const labels = () =>
  pressables().map(node => String(node.props.accessibilityLabel));
const reply = (data: unknown, meta?: Record<string, unknown>) => ({
  data: { data, meta },
});

function MatchesStub() {
  return null;
}

async function launch(initial: keyof Routes) {
  await act(async () => {
    app = ReactTestRenderer.create(
      <NavigationContainer>
        <Stack.Navigator initialRouteName={initial}>
          <Stack.Screen name="Dashboard" component={DashboardScreen} />
          <Stack.Screen name="Notifications" component={NotificationsScreen} />
          <Stack.Screen name="Matches" component={MatchesStub} />
          <Stack.Screen
            name="Settings"
            component={NotificationSettingsScreen}
          />
        </Stack.Navigator>
      </NavigationContainer>,
    );
  });
}

async function pressByLabel(label: string) {
  const target = pressables().find(node =>
    String(node.props.accessibilityLabel).includes(label),
  );
  if (!target) {
    throw new Error(`No button labelled ${label}`);
  }
  await act(async () => {
    await target.props.onPress();
  });
}

beforeEach(() => {
  jest.restoreAllMocks();
});

afterEach(async () => {
  await act(async () => app?.unmount());
});

test('time is shown as a short relative label', () => {
  const now = Date.parse('2026-12-22T12:00:00Z');
  expect(timeAgo('2026-12-22T11:59:40Z', now)).toBe('just now');
  expect(timeAgo('2026-12-22T11:30:00Z', now)).toBe('30 min ago');
  expect(timeAgo('2026-12-22T07:00:00Z', now)).toBe('5 h ago');
  expect(timeAgo('2026-12-21T10:00:00Z', now)).toBe('yesterday');
});

test('the dashboard shows every count from the server', async () => {
  jest.spyOn(apiClient, 'get').mockResolvedValue(reply(DASHBOARD));
  await launch('Dashboard');
  const text = screenText();
  for (const expected of [
    'NM1001',
    '80% complete',
    'Interests received',
    'Profile views (30 days)',
    'Gold until',
    'Profile boost is on',
    'Identity (under review)',
    'Verify your identity',
  ]) {
    expect(text).toContain(expected);
  }
  expect(labels()).toContain('Unread messages: 6');
  expect(labels()).toContain('Connections: 4');
});

test('a dashboard that fails to load can be retried', async () => {
  const get = jest
    .spyOn(apiClient, 'get')
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue(reply(DASHBOARD));
  await launch('Dashboard');
  expect(screenText()).toContain('Could not load your dashboard');
  const [retry] = app.root
    .findAllByType(AppButton)
    .filter(node => node.props.label === 'Try again');
  await act(async () => retry.props.onPress());
  expect(get).toHaveBeenCalledTimes(2);
  expect(screenText()).toContain('NM1001');
});

test('opening a notice marks it read and follows its link', async () => {
  jest
    .spyOn(apiClient, 'get')
    .mockResolvedValue(reply(NOTICES, { total: 2, unread: 2 }));
  const patch = jest
    .spyOn(apiClient, 'patch')
    .mockResolvedValue(reply({ ...NOTICES[1], read: true }));
  await launch('Notifications');
  expect(screenText()).toContain('2 unread');
  expect(screenText()).toContain('5 min ago');

  await pressByLabel('New matches for you');
  expect(patch).toHaveBeenCalledWith('/notifications/n-2/read');
  // The Matches stub renders nothing, so the notices screen is gone.
  expect(screenText()).not.toContain('2 unread');
});

test('mark all as read clears the unread count', async () => {
  jest
    .spyOn(apiClient, 'get')
    .mockResolvedValue(reply(NOTICES, { total: 2, unread: 2 }));
  const post = jest
    .spyOn(apiClient, 'post')
    .mockResolvedValue(reply({ marked: 2 }));
  await launch('Notifications');
  const [markAll] = app.root
    .findAllByType(AppButton)
    .filter(node => node.props.label === 'Mark all as read');
  await act(async () => markAll.props.onPress());
  expect(post).toHaveBeenCalledWith('/notifications/read-all');
  expect(screenText()).toContain('You are all caught up.');
});

test('an empty list says so', async () => {
  jest
    .spyOn(apiClient, 'get')
    .mockResolvedValue(reply([], { total: 0, unread: 0 }));
  await launch('Notifications');
  expect(screenText()).toContain('No notifications yet');
});

test('a preference change is saved at once', async () => {
  jest.spyOn(apiClient, 'get').mockResolvedValue(reply(PREFERENCES));
  const put = jest
    .spyOn(apiClient, 'put')
    .mockResolvedValue(
      reply([{ ...PREFERENCES[0], push: false }, PREFERENCES[1]]),
    );
  await launch('Settings');
  expect(screenText()).toContain('Interests received');
  const boxes = app.root.findAllByType(Checkbox);
  const push = boxes.find(
    node => node.props.label === 'Push' && node.props.checked,
  );
  await act(async () => push!.props.onChange(false));
  expect(put).toHaveBeenCalledWith('/notification-preferences', {
    preferences: [{ kind: 'interest_received', push: false }],
  });
  expect(
    app.root
      .findAllByType(Checkbox)
      .filter(node => node.props.label === 'Push')[0].props.checked,
  ).toBe(false);
});
