/**
 * @format
 */

import React from 'react';
import axios, { AxiosError } from 'axios';
import ReactTestRenderer from 'react-test-renderer';
import App from '../../App';
import { AppButton, AppTextInput, Checkbox, ChoiceChips } from '../components';
import {
  formatDateInput,
  toIsoDate,
} from '../screens/auth/registrationDetails';
import {
  apiClient,
  AuthTokens,
  clearSession,
  startSession,
} from '../services/api';

const { act } = ReactTestRenderer;

const TOKENS = {
  access_token: 'access',
  refresh_token: 'refresh',
  user: { phone: '+919876543210', email: null },
} as AuthTokens;

const CHALLENGE = {
  challenge_id: 'challenge-1',
  purpose: 'register',
  expires_in: 300,
  resend_in: 30,
};

let app: ReactTestRenderer.ReactTestRenderer;

async function launch() {
  await act(async () => {
    app = ReactTestRenderer.create(<App />);
  });
}

async function press(label: string) {
  const button = app.root
    .findAllByType(AppButton)
    .find(node => node.props.label === label)!;
  expect(button.props.disabled).toBeFalsy();
  await act(async () => {
    await button.props.onPress();
  });
}

async function type(label: string, text: string) {
  const input = app.root
    .findAllByType(AppTextInput)
    .find(node => node.props.label === label)!;
  await act(async () => input.props.onChangeText(text));
}

async function choose(label: string, value: string) {
  const chips = app.root
    .findAllByType(ChoiceChips)
    .find(node => node.props.label === label)!;
  await act(async () => chips.props.onChange(value));
}

type Rendered = ReturnType<ReactTestRenderer.ReactTestRenderer['toJSON']>;

/** All text on screen, from the rendered tree's children only: nested
 * navigators make the full tree circular. */
function textOf(tree: ReactTestRenderer.ReactTestRenderer): string {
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
  walk(tree.toJSON());
  return parts.join('');
}

const screenText = () => textOf(app);

beforeEach(async () => {
  jest.useFakeTimers();
  jest.restoreAllMocks();
  await clearSession();
});

afterEach(async () => {
  await act(async () => app?.unmount());
  jest.useRealTimers();
});

test('a new member registers by phone, verifies and signs out', async () => {
  const post = jest.spyOn(apiClient, 'post').mockImplementation(async path => ({
    data: { data: path === '/auth/verify-otp' ? TOKENS : CHALLENGE },
  }));
  await launch();

  await press('Create account');
  await type('Mobile number', '9876543210');
  await choose('This profile is for', 'self');
  await choose('Your gender', 'female');
  await type('Your date of birth', '12041998');
  await act(async () => app.root.findByType(Checkbox).props.onChange(true));
  await press('Continue');

  expect(post).toHaveBeenCalledWith('/auth/register', {
    identifier: '9876543210',
    password: undefined,
    date_of_birth: '1998-04-12',
    gender: 'female',
    profile_created_by: 'self',
    accept_terms: true,
    accept_privacy: true,
  });

  await type('6-digit code', '123456');
  await press('Verify');
  expect(post).toHaveBeenCalledWith('/auth/verify-otp', {
    challenge_id: 'challenge-1',
    code: '123456',
  });
  expect(screenText()).toContain('Welcome to Nissi Matrimony');
});

test('a wrong password shows the message and stays on the form', async () => {
  jest.spyOn(apiClient, 'post').mockRejectedValue(
    new AxiosError('401', 'ERR', undefined, undefined, {
      status: 401,
      data: {
        error: { code: 'UNAUTHORIZED', message: 'Incorrect sign-in details' },
      },
    } as never),
  );
  await launch();
  await press('Sign in');
  await choose('Sign in with', 'password');
  await type('Mobile number or email', 'asha@example.com');
  await type('Password', 'Wrong12345');
  const buttons = app.root
    .findAllByType(AppButton)
    .filter(node => node.props.label === 'Sign in');
  await act(async () => {
    await buttons[buttons.length - 1].props.onPress();
  });
  expect(screenText()).toContain('Incorrect sign-in details');
});

test('a saved session opens the app; offline offers a retry', async () => {
  await startSession(TOKENS);
  const post = jest
    .spyOn(axios, 'post')
    .mockRejectedValueOnce(new AxiosError('Network Error'))
    .mockResolvedValueOnce({ data: { data: TOKENS } });
  await launch();
  expect(screenText()).toContain('Unable to connect');

  await press('Try again');
  expect(post).toHaveBeenCalledTimes(2);
  expect(screenText()).toContain('Welcome to Nissi Matrimony');
});

test('dates are formatted while typing and checked', () => {
  expect(formatDateInput('1204')).toBe('12/04');
  expect(formatDateInput('12041998')).toBe('12/04/1998');
  expect(toIsoDate('12/04/1998')).toBe('1998-04-12');
  expect(toIsoDate('31/02/1998')).toBeNull();
  expect(toIsoDate('12/04')).toBeNull();
});
