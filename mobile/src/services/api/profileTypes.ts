/** Mirrors backend/app/modules/profiles/schemas.py. */
import { Gender, ProfileCreator } from './types';

export type ProfileStatus =
  | 'draft'
  | 'pending_approval'
  | 'approved'
  | 'rejected';
export type MaritalStatus =
  | 'never_married'
  | 'divorced'
  | 'widowed'
  | 'awaiting_divorce';
export type IncomeRange =
  | 'below_3_lakh'
  | '3_to_5_lakh'
  | '5_to_10_lakh'
  | '10_to_20_lakh'
  | '20_to_35_lakh'
  | '35_to_50_lakh'
  | 'above_50_lakh';
export type FamilyType = 'joint' | 'nuclear';
export type FamilyValues = 'traditional' | 'moderate' | 'liberal';
export type Diet = 'vegetarian' | 'eggetarian' | 'non_vegetarian' | 'vegan';
export type Habit = 'no' | 'occasionally' | 'yes';
export type Audience = 'all_members' | 'connections' | 'nobody';

export interface Education {
  degree: string | null;
  institution: string | null;
}

export interface Profession {
  occupation: string | null;
  company: string | null;
  income_range: IncomeRange | null;
}

export interface Family {
  father_occupation: string | null;
  mother_occupation: string | null;
  brothers: number | null;
  sisters: number | null;
  family_type: FamilyType | null;
  family_values: FamilyValues | null;
}

export interface Lifestyle {
  diet: Diet | null;
  smoking: Habit | null;
  drinking: Habit | null;
  hobbies: string[];
}

export interface PartnerPreferences {
  age_min: number | null;
  age_max: number | null;
  height_min_cm: number | null;
  height_max_cm: number | null;
  marital_statuses: MaritalStatus[];
  religions: string[];
  mother_tongues: string[];
  locations: string[];
  diets: Diet[];
  /** Words to find in a qualification or occupation. */
  educations: string[];
  occupations: string[];
  smoking: Habit[];
  drinking: Habit[];
  about_partner: string | null;
}

export interface PrivacySettings {
  photo_visibility: Audience;
  contact_visibility: Audience;
  income_visibility: Audience;
  hide_profile: boolean;
  /** Whether connections see when the member is online or was last seen. */
  show_online_status: boolean;
}

export interface ProfilePhoto {
  id: string;
  position: number;
  is_primary: boolean;
  status: 'pending' | 'approved';
  width: number;
  height: number;
  /** Short-lived links, relative to API_BASE_URL. */
  url: string;
  thumbnail_url: string;
}

export interface Profile {
  id: string;
  profile_id: string;
  status: ProfileStatus;
  rejection_reason: string | null;
  completion: number;
  missing_for_submission: string[];
  full_name: string | null;
  date_of_birth: string | null;
  age: number | null;
  gender: Gender | null;
  profile_created_by: ProfileCreator | null;
  marital_status: MaritalStatus | null;
  height_cm: number | null;
  mother_tongue: string | null;
  religion: string | null;
  community: string | null;
  country: string | null;
  state: string | null;
  city: string | null;
  about_me: string | null;
  education: Education;
  profession: Profession;
  family: Family;
  lifestyle: Lifestyle;
  preferences: PartnerPreferences;
  privacy: PrivacySettings;
  photos: ProfilePhoto[];
  submitted_at: string | null;
  approved_at: string | null;
  updated_at: string;
}

type Section<T> = Partial<T>;

export interface ProfileChanges {
  full_name?: string | null;
  marital_status?: MaritalStatus | null;
  height_cm?: number | null;
  mother_tongue?: string | null;
  religion?: string | null;
  community?: string | null;
  country?: string | null;
  state?: string | null;
  city?: string | null;
  about_me?: string | null;
  education?: Section<Education>;
  profession?: Section<Profession>;
  family?: Section<Family>;
  lifestyle?: Section<Lifestyle>;
}

export interface PickedPhoto {
  uri: string;
  type: string;
  name: string;
}
