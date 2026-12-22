/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { launchImageLibrary } from 'react-native-image-picker';
import {
  AppButton,
  AppTextInput,
  ChoiceChips,
  ProgressBar,
} from '../components';
import { ProfileNavigator } from '../navigation/ProfileNavigator';
import { heightLabel, HEIGHTS, listFromText } from '../screens/profile/options';
import { firstIncompleteStep, nextStep } from '../screens/profile/steps';
import { apiClient, Profile } from '../services/api';
import { AuthProvider } from '../store/AuthContext';
import { ProfileProvider } from '../store/ProfileContext';

const { act } = ReactTestRenderer;

const DRAFT: Profile = {
  id: 'p-1',
  profile_id: 'NM100001',
  status: 'draft',
  rejection_reason: null,
  completion: 0,
  missing_for_submission: ['full_name', 'city', 'about_me'],
  full_name: null,
  date_of_birth: '1998-04-12',
  age: 28,
  gender: 'female',
  profile_created_by: 'self',
  marital_status: null,
  height_cm: null,
  mother_tongue: null,
  religion: null,
  community: null,
  country: null,
  state: null,
  city: null,
  about_me: null,
  education: { degree: null, institution: null },
  profession: { occupation: null, company: null, income_range: null },
  family: {
    father_occupation: null,
    mother_occupation: null,
    brothers: null,
    sisters: null,
    family_type: null,
    family_values: null,
  },
  lifestyle: { diet: null, smoking: null, drinking: null, hobbies: [] },
  preferences: {
    age_min: null,
    age_max: null,
    height_min_cm: null,
    height_max_cm: null,
    marital_statuses: [],
    religions: [],
    mother_tongues: [],
    locations: [],
    diets: [],
    educations: [],
    occupations: [],
    smoking: [],
    drinking: [],
    about_partner: null,
  },
  privacy: {
    photo_visibility: 'all_members',
    contact_visibility: 'connections',
    income_visibility: 'connections',
    hide_profile: false,
    show_online_status: true,
  },
  photos: [],
  submitted_at: null,
  approved_at: null,
  updated_at: '2026-12-22T00:00:00Z',
};

let app: ReactTestRenderer.ReactTestRenderer;
const screenText = () => JSON.stringify(app.toJSON());
const reply = (data: unknown) => ({ data: { data } });

async function launch() {
  await act(async () => {
    app = ReactTestRenderer.create(
      <AuthProvider>
        <ProfileProvider>
          <NavigationContainer>
            <ProfileNavigator />
          </NavigationContainer>
        </ProfileProvider>
      </AuthProvider>,
    );
  });
}

function button(label: string) {
  const found = app.root
    .findAllByType(AppButton)
    .filter(node => node.props.label === label);
  expect(found.length).toBeGreaterThan(0);
  // Earlier screens stay mounted in the stack; the newest is last.
  return found[found.length - 1];
}

async function press(label: string) {
  const target = button(label);
  await act(async () => {
    await target.props.onPress();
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

test('a new member starts setup and saves the first step as a draft', async () => {
  jest.spyOn(apiClient, 'get').mockResolvedValue(reply(DRAFT));
  const patch = jest
    .spyOn(apiClient, 'patch')
    .mockImplementation(async (_path, body) =>
      reply({ ...DRAFT, ...(body as object), completion: 10 }),
    );
  await launch();

  expect(screenText()).toContain('NM100001');
  expect(screenText()).toContain('Not submitted yet');
  await press('Set up my profile');
  expect(screenText()).toContain('Step 1 of 9');

  const name = app.root
    .findAllByType(AppTextInput)
    .find(node => node.props.label === 'Full name')!;
  await act(async () => name.props.onChangeText('Asha Thomas'));
  const marital = app.root
    .findAllByType(ChoiceChips)
    .find(node => node.props.label === 'Marital status')!;
  await act(async () => marital.props.onChange('never_married'));
  await press('Save and continue');

  expect(patch).toHaveBeenCalledWith('/profiles/me', {
    full_name: 'Asha Thomas',
    marital_status: 'never_married',
    height_cm: null,
    mother_tongue: null,
    religion: null,
    community: null,
  });
  expect(screenText()).toContain('Step 2 of 9');
});

test('an incomplete profile cannot be submitted', async () => {
  jest.spyOn(apiClient, 'get').mockResolvedValue(reply(DRAFT));
  await launch();

  await press('Set up my profile');
  for (let step = 1; step < 9; step++) {
    await press('Skip for now');
  }
  expect(screenText()).toContain('This is how members will see your profile');
  expect(screenText()).toContain('Needed before you can submit');
  expect(button('Submit for approval').props.disabled).toBe(true);
});

test('submitting shows that the profile waits for approval', async () => {
  const complete = { ...DRAFT, missing_for_submission: [], completion: 90 };
  jest.spyOn(apiClient, 'get').mockResolvedValue(reply(complete));
  const post = jest
    .spyOn(apiClient, 'post')
    .mockResolvedValue(reply({ ...complete, status: 'pending_approval' }));
  await launch();

  await press('Continue setting up');
  expect(screenText()).toContain('This is how members will see your profile');
  await press('Submit for approval');

  expect(post).toHaveBeenCalledWith('/profiles/me/submit');
  expect(screenText()).toContain('Waiting for approval');
  expect(app.root.findByType(ProgressBar).props.percent).toBe(90);
});

test('cancelling the photo picker uploads nothing', async () => {
  jest.spyOn(apiClient, 'get').mockResolvedValue(reply(DRAFT));
  const post = jest.spyOn(apiClient, 'post');
  await launch();

  const photosItem = app.root
    .findAll(node => node.props.accessibilityRole === 'button')
    .find(
      node => node.findAll(child => child.props.children === 'Photos').length,
    )!;
  await act(async () => photosItem.props.onPress());
  expect(screenText()).toContain('No photos yet');

  await press('Add a photo');
  expect(launchImageLibrary).toHaveBeenCalled();
  expect(post).not.toHaveBeenCalled();
});

test('a failed load offers a retry', async () => {
  jest
    .spyOn(apiClient, 'get')
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue(reply(DRAFT));
  await launch();
  expect(screenText()).toContain('offline');
  await press('Try again');
  expect(screenText()).toContain('NM100001');
});

test('setup resumes at the first step with a missing field', () => {
  expect(firstIncompleteStep(['about_me', 'city'])).toBe('Location');
  expect(firstIncompleteStep([])).toBe('Preview');
  expect(nextStep('Preferences')).toBe('Preview');
  expect(nextStep('Preview')).toBeNull();
});

test('option helpers', () => {
  expect(listFromText(' Music, , reading ,')).toEqual(['Music', 'reading']);
  expect(HEIGHTS[0].label).toBe(`4' 0" (122 cm)`);
  expect(heightLabel(163)).toBe(`5' 4" (163 cm)`);
  expect(heightLabel(null)).toBeNull();
});
