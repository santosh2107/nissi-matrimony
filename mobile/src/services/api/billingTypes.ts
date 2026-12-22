/** Membership plans and payments (Sprint 9). Money is in paise. */

export interface Entitlements {
  premium: boolean;
  advanced_search: boolean;
  visibility_boost: boolean;
  chat: boolean;
  contact_access: boolean;
  /** Interests in any 24 hours; 0 means no limit. */
  interests_per_day: number;
}

export interface PlanFeatures {
  advanced_search: boolean;
  visibility_boost: boolean;
  chat: boolean;
  contact_access: boolean;
  /** null: the free limit applies; 0: no limit. */
  interests_per_day: number | null;
}

export interface PlanPrice {
  id: string;
  duration_months: number;
  amount_paise: number;
  currency: string;
}

export interface Plan {
  id: string;
  code: string;
  name: string;
  description: string | null;
  features: PlanFeatures;
  prices: PlanPrice[];
}

export interface PlanCatalogue {
  free: Entitlements;
  advanced_search_filters: string[];
  plans: Plan[];
}

export type SubscriptionState =
  | 'active'
  | 'upcoming'
  | 'expired'
  | 'cancelled'
  | 'refunded';

export interface Subscription {
  id: string;
  plan_name: string;
  duration_months: number;
  status: string;
  state: SubscriptionState;
  starts_at: string;
  ends_at: string;
  ended_at: string | null;
}

export interface MySubscription {
  entitlements: Entitlements;
  current: Subscription[];
  history: Subscription[];
}

export interface PaymentOrder {
  id: string;
  status: 'created' | 'paid' | 'failed';
  plan_name: string;
  duration_months: number;
  amount_paise: number;
  discount_paise: number;
  payable_paise: number;
  currency: string;
  provider: 'mock' | 'razorpay';
  provider_order_id: string | null;
  provider_key: string | null;
  failure_reason: string | null;
  expires_at: string;
  created_at: string;
}

export interface PurchaseResult {
  status: 'paid' | 'pending' | 'failed';
  order: PaymentOrder;
  subscription: Subscription | null;
}

export interface CheckoutResult {
  provider_payment_id: string;
  signature: string;
}

export interface Refund {
  id: string;
  amount_paise: number;
  status: 'pending' | 'processed' | 'failed';
  reason: string;
  created_at: string;
  processed_at: string | null;
}

export interface PaymentRecord {
  id: string;
  plan_name: string;
  duration_months: number;
  amount_paise: number;
  currency: string;
  provider: string;
  method: string | null;
  captured_at: string;
  invoice_number: string | null;
  refunded_paise: number;
  refunds: Refund[];
}

export interface Invoice {
  number: string;
  issued_at: string;
  billed_to: string | null;
  profile_code: string | null;
  plan_name: string;
  duration_months: number;
  amount_paise: number;
  discount_paise: number;
  total_paise: number;
  tax_percent: number;
  tax_paise: number;
  taxable_paise: number;
  currency: string;
  provider: string;
  provider_payment_id: string;
  refunded_paise: number;
}
