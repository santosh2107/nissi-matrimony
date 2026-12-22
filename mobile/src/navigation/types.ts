import { NavigatorScreenParams } from '@react-navigation/native';
import { OtpChallenge, PageSlug } from '../services/api';

export type BottomTabParamList = {
  Home: undefined;
  Discover: undefined;
  Interests: NavigatorScreenParams<InterestsStackParamList> | undefined;
  Chat: NavigatorScreenParams<ChatStackParamList> | undefined;
  Profile: NavigatorScreenParams<ProfileStackParamList> | undefined;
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
  // Same params as the steps, so one navigate call can open any of these screens.
  BlockedMembers: Step;
  Verification: Step;
  Premium: Step;
  PaymentHistory: Step;
  NotificationSettings: Step;
  Checkout: { planName: string; priceId: string };
  InfoPage: { slug: PageSlug; title: string };
};

/** Another member's profile; opened from Home, Discover and Interests. */
export type ProfileDetailParams = { id: string; name?: string | null };

export type DiscoverStackParamList = {
  DiscoverHome: undefined;
  Filters: undefined;
  SavedSearches: undefined;
  ProfileDetail: ProfileDetailParams;
};

export type HomeStackParamList = {
  Matches: undefined;
  Dashboard: undefined;
  Notifications: undefined;
  MatchSettings: undefined;
  ProfileDetail: ProfileDetailParams;
};

export type InterestsStackParamList = {
  InterestsHome: undefined;
  ProfileDetail: ProfileDetailParams;
};

export type ChatStackParamList = {
  Conversations: undefined;
  Conversation: { conversationId: string; name: string };
  ProfileDetail: ProfileDetailParams;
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
