import { apiClient } from './client';
import type { ApiResponse } from './types';
import type { Page } from './verificationReviewService';

/** Mirrors backend/app/modules/billing/schemas.py. Money is in paise. */
export interface PlanFeatures {
  advanced_search: boolean;
  visibility_boost: boolean;
  chat: boolean;
  contact_access: boolean;
  /** null: the free limit applies; 0: no limit. */
  interests_per_day: number | null;
}

export interface Entitlements {
  premium: boolean;
  advanced_search: boolean;
  visibility_boost: boolean;
  chat: boolean;
  contact_access: boolean;
  interests_per_day: number;
}

export interface AdminPrice {
  id: string;
  duration_months: number;
  amount_paise: number;
  currency: string;
  is_active: boolean;
  created_at: string;
}

export interface AdminPlan {
  id: string;
  code: string;
  name: string;
  description: string | null;
  sort_order: number;
  is_active: boolean;
  features: PlanFeatures;
  prices: AdminPrice[];
  created_at: string;
  updated_at: string;
}

export interface AdminPlans {
  free: Entitlements;
  durations: number[];
  currency: string;
  plans: AdminPlan[];
}

export interface PlanInput {
  code: string;
  name: string;
  description: string | null;
  features: PlanFeatures;
}

export interface Refund {
  id: string;
  amount_paise: number;
  status: 'pending' | 'processed' | 'failed';
  reason: string;
  created_at: string;
  processed_at: string | null;
}

export interface AdminPayment {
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
  user_id: string | null;
  profile_code: string | null;
  order_id: string;
  provider_payment_id: string;
  discount_paise: number;
  coupon_code: string | null;
  subscription_id: string | null;
  subscription_status: string | null;
}

export interface PaymentSummary {
  payments: number;
  collected_paise: number;
  refunded_paise: number;
  net_paise: number;
  currency: string;
}

export interface Coupon {
  id: string;
  code: string;
  kind: 'percent' | 'amount';
  value: number;
  plan_id: string | null;
  max_redemptions: number | null;
  redemptions: number;
  valid_from: string | null;
  valid_until: string | null;
  is_active: boolean;
  created_at: string;
}

export interface CouponInput {
  code: string;
  kind: 'percent' | 'amount';
  value: number;
  plan_id: string | null;
  max_redemptions: number | null;
  valid_until: string | null;
}

const SYMBOLS: Record<string, string> = { INR: '₹' };

export function formatMoney(paise: number, currency: string): string {
  const symbol = SYMBOLS[currency] ?? `${currency} `;
  return `${symbol}${(paise / 100).toFixed(2)}`;
}

/** "499" or "499.50" rupees → paise; null when it is not a positive amount. */
export function toPaise(rupees: string): number | null {
  const value = Number(rupees.trim());
  if (!rupees.trim() || !Number.isFinite(value) || value <= 0) {
    return null;
  }
  return Math.round(value * 100);
}

const data = <T>(response: { data: ApiResponse<T> }) => response.data.data as T;

export const fetchPlans = async () => data(await apiClient.get<ApiResponse<AdminPlans>>('/admin/plans'));

export const createPlan = async (input: PlanInput) =>
  data(await apiClient.post<ApiResponse<AdminPlan>>('/admin/plans', input));

export const updatePlan = async (
  planId: string,
  changes: Partial<Pick<AdminPlan, 'name' | 'description' | 'is_active' | 'features'>>,
) => data(await apiClient.patch<ApiResponse<AdminPlan>>(`/admin/plans/${planId}`, changes));

export const addPrice = async (planId: string, durationMonths: number, amountPaise: number) =>
  data(
    await apiClient.post<ApiResponse<AdminPlan>>(`/admin/plans/${planId}/prices`, {
      duration_months: durationMonths,
      amount_paise: amountPaise,
    }),
  );

export const setPriceActive = async (priceId: string, isActive: boolean) =>
  data(
    await apiClient.patch<ApiResponse<AdminPlan>>(`/admin/plans/prices/${priceId}`, {
      is_active: isActive,
    }),
  );

export async function fetchPayments(
  range: { start?: string; end?: string },
  page: number,
  pageSize = 20,
): Promise<{ page: Page<AdminPayment>; summary: PaymentSummary }> {
  const params = Object.fromEntries(Object.entries(range).filter(([, value]) => value));
  const response = await apiClient.get<ApiResponse<AdminPayment[]>>('/admin/payments', {
    params: { ...params, page, page_size: pageSize },
  });
  const meta = response.data.meta as { total: number; summary: PaymentSummary };
  return {
    page: { items: response.data.data ?? [], page, pageSize, total: meta.total },
    summary: meta.summary,
  };
}

export const refundPayment = async (
  paymentId: string,
  body: { amount_paise?: number; reason: string; end_subscription: boolean },
) =>
  data(await apiClient.post<ApiResponse<AdminPayment>>(`/admin/payments/${paymentId}/refunds`, body));

export const cancelSubscription = async (subscriptionId: string, reason: string) =>
  data(await apiClient.post(`/admin/subscriptions/${subscriptionId}/cancel`, { reason }));

export const fetchCoupons = async () => data(await apiClient.get<ApiResponse<Coupon[]>>('/admin/coupons'));

export const createCoupon = async (input: CouponInput) =>
  data(await apiClient.post<ApiResponse<Coupon>>('/admin/coupons', input));

export const setCouponActive = async (couponId: string, isActive: boolean) =>
  data(
    await apiClient.patch<ApiResponse<Coupon>>(`/admin/coupons/${couponId}`, { is_active: isActive }),
  );
