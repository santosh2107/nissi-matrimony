import {
  Diet,
  FamilyType,
  FamilyValues,
  Habit,
  IncomeRange,
  MaritalStatus,
} from './profileTypes';

export type SortOrder =
  | 'newest'
  | 'recently_active'
  | 'age_ascending'
  | 'age_descending';

/** Search filters; mirrors backend SearchFilters. Leave a filter out for "any". */
export interface SearchFilters {
  profile_id?: string | null;
  age_min?: number | null;
  age_max?: number | null;
  height_min_cm?: number | null;
  height_max_cm?: number | null;
  marital_statuses?: MaritalStatus[];
  religions?: string[];
  mother_tongues?: string[];
  country?: string | null;
  state?: string | null;
  city?: string | null;
  education?: string | null;
  occupation?: string | null;
  diets?: Diet[];
  smoking?: Habit[];
  drinking?: Habit[];
  income_ranges?: IncomeRange[];
  with_photo?: boolean;
}

export interface ProfileCard {
  id: string;
  profile_id: string;
  full_name: string | null;
  age: number | null;
  /** 'male' or 'female'; picks the stand-in figure when there is no photo. */
  gender?: string | null;
  height_cm: number | null;
  marital_status: MaritalStatus | null;
  religion: string | null;
  mother_tongue: string | null;
  city: string | null;
  state: string | null;
  country: string | null;
  education: string | null;
  occupation: string | null;
  photo_url: string | null;
  active_recently: boolean;
  /** Staff approved an identity document. */
  id_verified: boolean;
  is_new: boolean;
}

export interface PublicPhoto {
  id: string;
  is_primary: boolean;
  url: string;
  thumbnail_url: string;
}

/** Another member's profile, as their privacy settings allow. */
export interface PublicProfile {
  id: string;
  profile_id: string;
  full_name: string | null;
  age: number | null;
  gender: string | null;
  profile_created_by: string | null;
  marital_status: MaritalStatus | null;
  height_cm: number | null;
  mother_tongue: string | null;
  religion: string | null;
  community: string | null;
  country: string | null;
  state: string | null;
  city: string | null;
  about_me: string | null;
  degree: string | null;
  institution: string | null;
  occupation: string | null;
  company: string | null;
  income_range: IncomeRange | null;
  father_occupation: string | null;
  mother_occupation: string | null;
  brothers: number | null;
  sisters: number | null;
  family_type: FamilyType | null;
  family_values: FamilyValues | null;
  diet: Diet | null;
  smoking: Habit | null;
  drinking: Habit | null;
  hobbies: string[];
  photos: PublicPhoto[];
  active_recently: boolean;
  id_verified: boolean;
}

export interface SavedSearch {
  id: string;
  name: string;
  filters: SearchFilters;
  created_at: string;
  updated_at: string;
}

export interface RecentSearch {
  filters: SearchFilters;
  created_at: string;
}

export interface NearPlace {
  city: string | null;
  state: string;
  country: string;
}

export interface ResultPage {
  items: ProfileCard[];
  page: number;
  total: number;
  hasMore: boolean;
  /** Only for nearby results; null when the member's profile has no state. */
  near?: NearPlace | null;
}
