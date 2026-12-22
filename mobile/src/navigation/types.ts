import { OtpChallenge } from '../services/api';

export type BottomTabParamList = {
  Home: undefined;
  Discover: undefined;
  Interests: undefined;
  Chat: undefined;
  Profile: undefined;
};

type Step = { wizard?: boolean } | undefined;

export type ProfileStackParamList = {
  ProfileHome: undefined;
  BasicDetails: Step;
  Location: Step;
  EducationCareer: Step;
  Family: Step;
  Lifestyle: Step;
  About: Step;
  Photos: Step;
  Preferences: Step;
  Preview: Step;
  Privacy: Step;
};

export type DiscoverStackParamList = {
  DiscoverHome: undefined;
  Filters: undefined;
  SavedSearches: undefined;
  ProfileDetail: { id: string; name?: string | null };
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
