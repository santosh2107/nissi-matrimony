/**
 * @format
 */

import React from 'react';
import { AxiosError } from 'axios';
import ReactTestRenderer from 'react-test-renderer';
import { launchImageLibrary } from 'react-native-image-picker';
import { AppButton, ChoiceChips } from '../components';
import { VerificationScreen } from '../screens/profile/VerificationScreen';
import { apiClient, VerificationOverview } from '../services/api';

const { act } = ReactTestRenderer;

const REJECTED: VerificationOverview = {
  phone_verified: true,
  email_verified: false,
  id_verified: false,
  id_verification: {
    id: 'v-1',
    document_type: 'passport',
    status: 'rejected',
    rejection_reason: 'The photo is blurred',
    submitted_at: '2026-12-20T00:00:00Z',
    reviewed_at: '2026-12-21T00:00:00Z',
  },
  can_submit: true,
  document_types: ['passport', 'driving_licence', 'voter_id', 'pan_card'],
};

const PENDING: VerificationOverview = {
  ...REJECTED,
  can_submit: false,
  id_verification: {
    ...REJECTED.id_verification!,
    id: 'v-2',
    document_type: 'driving_licence',
    status: 'pending',
    rejection_reason: null,
    reviewed_at: null,
  },
};

let app: ReactTestRenderer.ReactTestRenderer;
const screenText = () => JSON.stringify(app.toJSON());
const reply = (data: unknown) => ({ data: { data } });

async function launch() {
  await act(async () => {
    app = ReactTestRenderer.create(<VerificationScreen />);
  });
}

function buttons(label: string) {
  return app.root
    .findAllByType(AppButton)
    .filter(node => String(node.props.label).startsWith(label));
}

async function press(label: string) {
  const [target] = buttons(label);
  expect(target).toBeDefined();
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

test('a rejected document shows the reason and can be sent again', async () => {
  const get = jest
    .spyOn(apiClient, 'get')
    .mockResolvedValueOnce(reply(REJECTED))
    .mockResolvedValueOnce(reply(PENDING));
  const post = jest
    .spyOn(apiClient, 'post')
    .mockResolvedValue(reply(PENDING.id_verification));
  await launch();

  const text = screenText();
  expect(text).toContain('The photo is blurred');
  expect(text).toContain('Mobile number');
  expect(text).not.toContain('Aadhaar card');

  await press('Send for verification');
  expect(screenText()).toContain('add a photo of the front');
  expect(post).not.toHaveBeenCalled();

  const chips = app.root.findByType(ChoiceChips);
  expect(chips.props.options.map((o: { label: string }) => o.label)).toEqual([
    'Passport',
    'Driving licence',
    'Voter ID',
    'PAN card',
  ]);
  await act(async () => chips.props.onChange('driving_licence'));
  (launchImageLibrary as jest.Mock).mockResolvedValueOnce({
    assets: [
      { uri: 'file:///front.jpg', type: 'image/jpeg', fileName: 'f.jpg' },
    ],
  });
  await press('Add photo of the front');
  expect(buttons('Front added').length).toBe(1);

  await press('Send for verification');
  expect(post).toHaveBeenCalledWith(
    '/verification/requests',
    expect.any(FormData),
    expect.objectContaining({ timeout: 60000 }),
  );
  expect(get).toHaveBeenCalledTimes(2);
  expect(screenText()).toContain('Waiting for review');
  expect(buttons('Send for verification')).toHaveLength(0);
});

test('a verified member sees the badge note, and a failed load can retry', async () => {
  jest
    .spyOn(apiClient, 'get')
    .mockRejectedValueOnce(new AxiosError('Network Error'))
    .mockResolvedValueOnce(
      reply({
        ...REJECTED,
        id_verified: true,
        can_submit: false,
        id_verification: {
          ...REJECTED.id_verification!,
          status: 'approved',
          rejection_reason: null,
        },
      }),
    );
  await launch();
  expect(screenText()).toContain('Could not load verification');
  await press('Try again');
  expect(screenText()).toContain('Your identity is verified');
  expect(buttons('Send for verification')).toHaveLength(0);
});
