import { ProfileStackParamList } from '../../navigation/types';

export type StepRoute = Exclude<
  keyof ProfileStackParamList,
  | 'ProfileHome'
  | 'Privacy'
  | 'BlockedMembers'
  | 'Verification'
  | 'Premium'
  | 'PaymentHistory'
  | 'NotificationSettings'
  | 'Checkout'
  | 'InfoPage'
>;

/** The order of first-time profile setup. */
export const WIZARD_STEPS: readonly { route: StepRoute; title: string }[] = [
  { route: 'BasicDetails', title: 'Basic details' },
  { route: 'Location', title: 'Location' },
  { route: 'EducationCareer', title: 'Education and career' },
  { route: 'Family', title: 'Family' },
  { route: 'Lifestyle', title: 'Lifestyle and hobbies' },
  { route: 'About', title: 'About me' },
  { route: 'Photos', title: 'Photos' },
  { route: 'Preferences', title: 'Partner preferences' },
  { route: 'Preview', title: 'Preview and submit' },
];

export function stepIndex(route: StepRoute): number {
  return WIZARD_STEPS.findIndex(step => step.route === route);
}

export function nextStep(route: StepRoute): StepRoute | null {
  return WIZARD_STEPS[stepIndex(route) + 1]?.route ?? null;
}

/** Where to pick up setup: the first step with a required field missing. */
export function firstIncompleteStep(missing: string[]): StepRoute {
  const stepOf: Record<string, StepRoute> = {
    full_name: 'BasicDetails',
    marital_status: 'BasicDetails',
    height_cm: 'BasicDetails',
    mother_tongue: 'BasicDetails',
    country: 'Location',
    state: 'Location',
    city: 'Location',
    'education.degree': 'EducationCareer',
    'profession.occupation': 'EducationCareer',
    about_me: 'About',
  };
  const steps = missing.map(field => stepOf[field]).filter(Boolean);
  return steps.sort((a, b) => stepIndex(a) - stepIndex(b))[0] ?? 'Preview';
}
