import { OtpChallenge } from '../services/api';

export type BottomTabParamList = {
  Home: undefined;
  Discover: undefined;
  Interests: undefined;
  Chat: undefined;
  Profile: undefined;
};

export type AuthStackParamList = {
  Welcome: undefined;
  Login: undefined;
  Register: undefined;
  Otp: { challenge: OtpChallenge; identifier: string };
  ForgotPassword: undefined;
  ResetPassword: { challenge: OtpChallenge; identifier: string };
  CompleteRegistration: { googleIdToken: string };
};
