/**
 * @format
 */

import React from 'react';
import { AxiosError } from 'axios';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import {
  AppButton,
  AppTextInput,
  ChoiceChips,
  ProfileCardItem,
} from '../components';
import { DiscoverNavigator } from '../navigation/DiscoverNavigator';
import { describeFilters } from '../screens/discover/format';
import {
  activeFilters,
  apiClient,
  ProfileCard,
  PublicProfile,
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
  active_recently: true,
  id_verified: false,
  is_new: false,
};

const DETAIL: PublicProfile = {
  id: 'p-2',
  profile_id: 'NM100002',
  full_name: 'Asha Thomas',
  age: 27,
  gender: 'female',
  profile_created_by: 'self',
  marital_status: 'never_married',
  height_cm: 163,
  mother_tongue: 'Malayalam',
  religion: 'Christian',
  community: null,
  country: 'India',
  state: 'Kerala',
  city: 'Kochi',
  about_me: 'I care for people and love music.',
  degree: 'M.Sc. Nursing',
  institution: null,
  occupation: 'Nurse',
  company: null,
  income_range: null,
  father_occupation: null,
  mother_occupation: null,
  brothers: null,
  sisters: null,
  family_type: null,
  family_values: null,
  diet: 'vegetarian',
  smoking: null,
  drinking: null,
  hobbies: [],
  photos: [],
  active_recently: true,
  id_verified: false,
};

let app: ReactTestRenderer.ReactTestRenderer;
type Rendered = ReturnType<ReactTestRenderer.ReactTestRenderer['toJSON']>;

/** All text on screen, from the rendered tree's children only. */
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
const page = (items: ProfileCard[], total = items.length, extra = {}) => ({
  data: { data: items, meta: { page: 1, page_size: 20, total, ...extra } },
});

async function launch() {
  await act(async () => {
    app = ReactTestRenderer.create(
      <NavigationContainer>
        <DiscoverNavigator />
      </NavigationContainer>,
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

test('results load, and a result opens the profile and counts the view', async () => {
  const get = jest.spyOn(apiClient, 'get').mockImplementation(async path => {
    if (path === '/matches/p-2/score') {
      throw new AxiosError('Network Error');
    }
    return path === '/profiles/p-2' ? { data: { data: DETAIL } } : page([CARD]);
  });
  const post = jest.spyOn(apiClient, 'post').mockResolvedValue({ data: {} });
  await launch();

  expect(get).toHaveBeenCalledWith(
    '/discovery/profiles',
    expect.objectContaining({
      params: { sort: 'newest', page: 1, page_size: 20 },
    }),
  );
  expect(screenText()).toContain('Asha Thomas');
  expect(screenText()).toContain('1 profile');
  expect(screenText()).toContain('Active recently');

  const card = app.root.findByType(ProfileCardItem);
  await act(async () => card.props.onPress());
  expect(screenText()).toContain('I care for people and love music.');
  expect(post).toHaveBeenCalledWith('/profiles/p-2/view');
  // A missing match score never stops the profile from being read.
  expect(screenText()).toContain('Could not load your match');
});

test('searching by profile ID sends only the ID', async () => {
  const get = jest.spyOn(apiClient, 'get').mockResolvedValue(page([]));
  await launch();
  const idInput = () =>
    app.root
      .findAllByType(AppTextInput)
      .find(node => node.props.label === 'Search by profile ID')!;
  await act(async () => idInput().props.onChangeText(' nm100002 '));
  await press('Go');

  expect(get).toHaveBeenLastCalledWith(
    '/discovery/profiles',
    expect.objectContaining({
      params: {
        profile_id: 'NM100002',
        sort: 'newest',
        page: 1,
        page_size: 20,
      },
    }),
  );
  expect(screenText()).toContain('No profiles match');
  expect(idInput().props.value).toBe('NM100002');

  // Clearing the search empties the box too, so it never shows a stale ID.
  await act(async () => idInput().props.onChangeText(''));
  await press('Go');
  expect(idInput().props.value).toBe('');
});

test('nearby explains when the member has not said where they live', async () => {
  const get = jest
    .spyOn(apiClient, 'get')
    .mockImplementation(async path =>
      path === '/discovery/nearby' ? page([], 0, { near: null }) : page([CARD]),
    );
  await launch();
  const modes = app.root.findByType(ChoiceChips);
  await act(async () => modes.props.onChange('nearby'));

  expect(get).toHaveBeenLastCalledWith('/discovery/nearby', expect.anything());
  expect(screenText()).toContain('Add where you live');
});

test('a failed search can be retried', async () => {
  const get = jest
    .spyOn(apiClient, 'get')
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue(page([CARD]));
  await launch();
  expect(screenText()).toContain('Could not load profiles');
  await press('Try again');
  expect(get).toHaveBeenCalledTimes(2);
  expect(screenText()).toContain('Asha Thomas');
});

test('filters drop empty values and describe the search', () => {
  expect(
    activeFilters({
      age_min: 25,
      age_max: null,
      religions: [],
      city: '',
      with_photo: false,
      diets: ['vegetarian'],
    }),
  ).toEqual({ age_min: 25, diets: ['vegetarian'] });
  expect(describeFilters({})).toBe('All profiles');
  expect(
    describeFilters({
      age_min: 25,
      age_max: 30,
      city: 'Kochi',
      with_photo: true,
    }),
  ).toBe('Age 25–30 · Kochi · With photo');
});
