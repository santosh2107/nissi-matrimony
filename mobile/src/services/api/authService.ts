import { apiClient } from './client';
import {
  ApiResponse,
  AuthTokens,
  OtpChallenge,
  RegistrationDetails,
} from './types';

async function post<T>(path: string, body: object): Promise<T> {
  const response = await apiClient.post<ApiResponse<T>>(path, body);
  return response.data.data as T;
}

export const authService = {
  register: (
    request: RegistrationDetails & { identifier: string; password?: string },
  ) => post<OtpChallenge>('/auth/register', request),

  sendLoginOtp: (identifier: string) =>
    post<OtpChallenge>('/auth/send-otp', { identifier }),

  resendOtp: (challengeId: string) =>
    post<OtpChallenge>('/auth/resend-otp', { challenge_id: challengeId }),

  verifyOtp: (challengeId: string, code: string) =>
    post<AuthTokens>('/auth/verify-otp', { challenge_id: challengeId, code }),

  login: (identifier: string, password: string) =>
    post<AuthTokens>('/auth/login', { identifier, password }),

  google: (idToken: string, registration?: RegistrationDetails) =>
    post<AuthTokens>('/auth/google', { id_token: idToken, registration }),

  forgotPassword: (identifier: string) =>
    post<OtpChallenge>('/auth/forgot-password', { identifier }),

  resetPassword: (challengeId: string, code: string, newPassword: string) =>
    post<null>('/auth/reset-password', {
      challenge_id: challengeId,
      code,
      new_password: newPassword,
    }),

  logout: (allDevices: boolean) =>
    post<null>('/auth/logout', { all_devices: allDevices }),

  requestDeletion: async () => {
    await apiClient.delete('/users/me');
  },
};
