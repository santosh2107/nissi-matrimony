/**
 * @format
 */

import axios, { AxiosAdapter, AxiosError, AxiosResponse } from 'axios';
import {
  apiClient,
  AuthTokens,
  clearSession,
  refreshSession,
  setSessionEndedListener,
  startSession,
  toFormErrors,
} from '../services/api';
import { refreshTokenStore } from '../services/storage/refreshTokenStore';

const tokens = (n: number) =>
  ({
    access_token: `access-${n}`,
    refresh_token: `refresh-${n}`,
  } as AuthTokens);

function failure(status: number, error: object): AxiosError {
  return new AxiosError('failed', 'ERR', undefined, undefined, {
    status,
    data: { success: false, data: null, error },
  } as AxiosResponse);
}

/** Accepts only `validToken`, like the server after older tokens expire. */
function serverAccepting(validToken: string): AxiosAdapter {
  return async config => {
    const response = {
      status: 200,
      statusText: '',
      headers: {},
      config,
      data: { success: true, data: 'ok', error: null },
    };
    if (config.headers.Authorization !== `Bearer ${validToken}`) {
      throw new AxiosError('401', 'ERR', config, undefined, {
        ...response,
        status: 401,
      });
    }
    return response;
  };
}

beforeEach(async () => {
  jest.restoreAllMocks();
  setSessionEndedListener(null);
  await clearSession();
});

test('parallel requests with an expired token share a single refresh', async () => {
  await startSession(tokens(1));
  apiClient.defaults.adapter = serverAccepting('access-2');
  const post = jest
    .spyOn(axios, 'post')
    .mockResolvedValue({ data: { data: tokens(2) } });

  const responses = await Promise.all([
    apiClient.get('/a'),
    apiClient.get('/b'),
  ]);

  expect(responses.map(r => r.status)).toEqual([200, 200]);
  expect(post).toHaveBeenCalledTimes(1);
  expect(await refreshTokenStore.load()).toBe('refresh-2');
});

test('a refused refresh token ends the session', async () => {
  await startSession(tokens(1));
  const ended = jest.fn();
  setSessionEndedListener(ended);
  jest.spyOn(axios, 'post').mockRejectedValue(failure(401, {}));

  expect(await refreshSession()).toBeNull();
  expect(ended).toHaveBeenCalledTimes(1);
  expect(await refreshTokenStore.load()).toBeNull();
});

test('being offline keeps the saved session', async () => {
  await startSession(tokens(1));
  jest.spyOn(axios, 'post').mockRejectedValue(new AxiosError('Network Error'));

  await expect(refreshSession()).rejects.toThrow('Network Error');
  expect(await refreshTokenStore.load()).toBe('refresh-1');
});

test('validation errors are placed on their fields', () => {
  const errors = toFormErrors(
    failure(422, {
      code: 'VALIDATION_ERROR',
      message: 'Request validation failed',
      details: [
        { loc: ['body', 'identifier'], msg: 'Value error, Enter a valid email' },
        { loc: ['body'], msg: 'Value error, Must be at least 21 years old' },
      ],
    }),
  );
  expect(errors).toEqual({
    message: 'Must be at least 21 years old',
    fields: { identifier: 'Enter a valid email' },
  });
});

test('rate limits say how long to wait', () => {
  const error = (retry_after: number) =>
    failure(429, {
      code: 'RATE_LIMITED',
      message: 'Too many attempts',
      details: { retry_after },
    });
  expect(toFormErrors(error(20)).message).toContain('20 seconds');
  expect(toFormErrors(error(900)).message).toContain('15 minutes');
});
