import { ProfileCard } from './discoveryTypes';

export type InterestStatus = 'pending' | 'accepted' | 'rejected' | 'withdrawn';
export type InterestAction = 'accept' | 'reject' | 'withdraw';
export type InterestDirection = 'sent' | 'received';

export interface Interest {
  id: string;
  direction: InterestDirection;
  status: InterestStatus;
  created_at: string;
  responded_at: string | null;
}

export interface InterestItem extends Interest {
  profile: ProfileCard;
}

export interface ConnectionItem {
  id: string;
  connected_at: string;
  profile: ProfileCard;
}

export interface ShortlistItem {
  note: string | null;
  created_at: string;
  profile: ProfileCard;
}

export interface BlockedMember {
  /** The blocked member's profile, used to unblock. */
  id: string;
  profile_id: string | null;
  full_name: string | null;
  blocked_at: string;
}

/** Why an interest cannot be sent to a profile now. */
export type InterestBlocker =
  | 'pending'
  | 'connected'
  | 'declined_recently'
  | 'daily_limit'
  | 'profile_not_approved'
  | 'not_allowed';

export interface Relationship {
  interest: Interest | null;
  connection_id: string | null;
  shortlisted: boolean;
  note: string | null;
  can_send_interest: boolean;
  interest_blocked_by: InterestBlocker | null;
  /** Null when there is no daily limit. */
  interests_left_today: number | null;
}

export interface Contact {
  phone: string | null;
  email: string | null;
}

/** A report category code from GET /reports/categories; staff manage the list. */
export type ReportReason = string;

export type ReportKind = 'profile' | 'conversation';

export interface ReportCategory {
  code: ReportReason;
  label: string;
  for_profiles: boolean;
  for_conversations: boolean;
}

export interface ListPage<T> {
  items: T[];
  page: number;
  total: number;
  hasMore: boolean;
}
