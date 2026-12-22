/**
 * @format
 */

import React from 'react';
import { AxiosError } from 'axios';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import {
  AppButton,
  ChoiceChips,
  MultiChoiceChips,
  ProfileCardItem,
} from '../components';
import { HomeNavigator } from '../navigation/HomeNavigator';
import { MatchSettingsScreen } from '../screens/matches/MatchSettingsScreen';
import {
  apiClient,
  MatchCard,
  MatchScore,
  PublicProfile,
} from '../services/api';

const { act } = ReactTestRenderer;

const CARD: MatchCard = {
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
  score: 82,
  highlights: ['Lives in one of your preferred places'],
};

const DETAIL = {
  id: 'p-2',
  profile_id: 'NM100002',
  full_name: 'Asha Thomas',
  age: 27,
  about_me: 'I care for people and love music.',
  hobbies: [],
  photos: [],
  active_recently: false,
  id_verified: false,
} as unknown as PublicProfile;

const SCORE: MatchScore = {
  profile_id: 'p-2',
  score: 82,
  meets_your_must_haves: true,
  factors: [
    {
      factor: 'location',
      label: 'Location',
      weight: 15,
      outcome: 'match',
      reason: 'Lives in one of your preferred places',
    },
    {
      factor: 'education',
      label: 'Education',
      weight: 10,
      outcome: 'not_stated',
      reason: 'No preference stated',
    },
  ],
  feedback: null,
  note: 'It does not predict whether a marriage would succeed.',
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

const page = (items: MatchCard[]) => ({
  data: {
    data: items,
    meta: { page: 1, page_size: 20, total: items.length },
  },
});

async function render(element: React.ReactElement) {
  await act(async () => {
    app = ReactTestRenderer.create(
      <NavigationContainer>{element}</NavigationContainer>,
    );
  });
}

async function press(label: string) {
  const found = app.root
    .findAllByType(AppButton)
    .filter(node => node.props.label === label);
  expect(found.length).toBeGreaterThan(0);
  await act(async () => {
    await found[found.length - 1].props.onPress();
  });
}

beforeEach(() => {
  jest.useFakeTimers();
  jest.restoreAllMocks();
});

afterEach(async () => {
  await act(async () => app?.unmount());
  jest.useRealTimers();
});

test('matches show their score, and a profile explains it and takes feedback', async () => {
  const get = jest.spyOn(apiClient, 'get').mockImplementation(async path => {
    if (path === '/profiles/p-2') {
      return { data: { data: DETAIL } };
    }
    if (path === '/matches/p-2/score') {
      return { data: { data: SCORE } };
    }
    return page([CARD]);
  });
  const post = jest.spyOn(apiClient, 'post').mockResolvedValue({ data: {} });
  await render(<HomeNavigator />);

  expect(get).toHaveBeenCalledWith('/matches/recommended', {
    params: { page: 1, page_size: 20 },
  });
  expect(screenText()).toContain('Welcome to Nissi Matrimony');
  expect(screenText()).toContain('82% match');
  expect(screenText()).toContain('Lives in one of your preferred places');

  const chips = app.root
    .findAllByType(ChoiceChips)
    .find(node => node.props.label === 'Show')!;
  await act(async () => chips.props.onChange('daily'));
  expect(get).toHaveBeenLastCalledWith('/matches/daily');
  await act(async () => chips.props.onChange('new'));
  expect(get).toHaveBeenLastCalledWith('/matches/recommended', {
    params: { page: 1, page_size: 20, only_new: true },
  });

  await act(async () => app.root.findByType(ProfileCardItem).props.onPress());
  expect(screenText()).toContain('I care for people and love music.');
  expect(screenText()).toContain('82%');
  expect(screenText()).toContain('No preference');
  expect(screenText()).toContain('does not predict');

  await press('Not interested');
  expect(post).toHaveBeenCalledWith('/matches/feedback', {
    profile_id: 'p-2',
    action: 'not_interested',
  });
  expect(screenText()).toContain('will not be suggested to you again');
  await press('Not interested ✓');
  expect(post).toHaveBeenLastCalledWith('/matches/feedback', {
    profile_id: 'p-2',
    action: 'clear',
  });
});

test('no matches suggests widening preferences; a failure can be retried', async () => {
  // The first matches request fails; Home's notices load on their own.
  let matchRequests = 0;
  jest.spyOn(apiClient, 'get').mockImplementation(async url => {
    if (!String(url).startsWith('/matches')) {
      return { data: { data: [] } };
    }
    matchRequests += 1;
    if (matchRequests === 1) {
      throw new AxiosError('Network Error');
    }
    return page([]);
  });
  await render(<HomeNavigator />);
  expect(screenText()).toContain('Could not load your matches');

  await press('Try again');
  expect(matchRequests).toBe(2);
  expect(screenText()).toContain('No matches yet');
  expect(screenText()).toContain('Edit partner preferences');
});

test('must-haves load and save', async () => {
  jest
    .spyOn(apiClient, 'get')
    .mockResolvedValue({ data: { data: { must_have: ['religion'] } } });
  const patch = jest
    .spyOn(apiClient, 'patch')
    .mockResolvedValue({ data: { data: { must_have: ['religion', 'age'] } } });
  await render(<MatchSettingsScreen />);

  const chips = app.root.findByType(MultiChoiceChips);
  expect(chips.props.value).toEqual(['religion']);
  await act(async () => chips.props.onChange(['religion', 'age']));
  await press('Save');
  expect(patch).toHaveBeenCalledWith('/matches/preferences', {
    must_have: ['religion', 'age'],
  });
  expect(screenText()).toContain('Saved. Your matches will be updated.');
});
