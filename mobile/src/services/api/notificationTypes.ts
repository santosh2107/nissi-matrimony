import { Entitlements, Subscription } from './billingTypes';

export type NotificationKind =
  | 'interest_received'
  | 'interest_accepted'
  | 'message_received'
  | 'profile_viewed'
  | 'new_matches'
  | 'verification_approved'
  | 'verification_rejected'
  | 'payment_received'
  | 'subscription_expiring'
  | 'announcement';

/** A notice. It never names the member who caused it. */
export interface AppNotification {
  id: string;
  kind: NotificationKind;
  title: string;
  body: string;
  /** A path inside the app, such as "chat/<id>" or "matches". */
  deep_link: string;
  read: boolean;
  created_at: string;
}

export interface NotificationPage {
  items: AppNotification[];
  page: number;
  total: number;
  unread: number;
  hasMore: boolean;
}

export interface NotificationPreference {
  kind: NotificationKind;
  in_app: boolean;
  push: boolean;
  email: boolean;
}

export type PreferenceChannel = 'in_app' | 'push' | 'email';

export interface Dashboard {
  profile: {
    has_profile: boolean;
    profile_id: string | null;
    status: string | null;
    completion: number;
  };
  matches: { recommended: number; new: number };
  interests: { received_pending: number; sent_pending: number };
  connections: number;
  shortlisted: number;
  profile_views: number;
  profile_views_days: number;
  unread_messages: number;
  unread_notifications: number;
  membership: { entitlements: Entitlements; current: Subscription[] };
  verification: {
    phone_verified: boolean;
    email_verified: boolean;
    id_verified: boolean;
    id_status: string | null;
  };
}
