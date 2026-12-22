import { ProfileCard } from './discoveryTypes';

/** A recommended profile with its compatibility; mirrors backend MatchCard. */
export interface MatchCard extends ProfileCard {
  /** 0 to 100, or null when nothing could be compared. */
  score: number | null;
  highlights: string[];
}

export interface MatchPage {
  items: MatchCard[];
  page: number;
  total: number;
  hasMore: boolean;
}

export type MatchFactor =
  | 'age'
  | 'basics'
  | 'location'
  | 'education'
  | 'profession'
  | 'lifestyle'
  | 'hobbies'
  | 'mutual';

export type MatchOutcome =
  | 'match'
  | 'partial'
  | 'no_match'
  | 'not_stated'
  | 'missing';

export type MatchFeedback = 'good_match' | 'not_interested';

export interface MatchFactorResult {
  factor: MatchFactor;
  label: string;
  weight: number;
  outcome: MatchOutcome;
  reason: string;
}

export interface MatchScore {
  profile_id: string;
  score: number | null;
  meets_your_must_haves: boolean;
  factors: MatchFactorResult[];
  feedback: MatchFeedback | null;
  note: string;
}

export type MustHave =
  | 'age'
  | 'height'
  | 'marital_status'
  | 'religion'
  | 'mother_tongue'
  | 'location'
  | 'diet';
