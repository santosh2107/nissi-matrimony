import { apiClient } from './client';
import { ApiResponse } from './types';
import {
  CheckoutResult,
  Invoice,
  MySubscription,
  PaymentOrder,
  PaymentRecord,
  PlanCatalogue,
  PurchaseResult,
} from './billingTypes';

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

const SYMBOLS: Record<string, string> = { INR: '₹' };

/** 49900 paise → "₹499.00". */
export function formatMoney(paise: number, currency: string): string {
  const symbol = SYMBOLS[currency] ?? `${currency} `;
  return `${symbol}${(paise / 100).toFixed(2)}`;
}

export function durationLabel(months: number): string {
  if (months === 12) {
    return '1 year';
  }
  return months === 1 ? '1 month' : `${months} months`;
}

export const billingService = {
  plans: async () =>
    unwrap(await apiClient.get<ApiResponse<PlanCatalogue>>('/plans')),

  mine: async () =>
    unwrap(
      await apiClient.get<ApiResponse<MySubscription>>('/subscriptions/me'),
    ),

  history: async () =>
    unwrap(
      await apiClient.get<ApiResponse<PaymentRecord[]>>('/payments/history'),
    ),

  invoice: async (paymentId: string) =>
    unwrap(
      await apiClient.get<ApiResponse<Invoice>>(
        `/payments/${paymentId}/invoice`,
      ),
    ),

  /** The server sets the price; only the plan price and a coupon are sent. */
  createOrder: async (planPriceId: string, couponCode: string | null) =>
    unwrap(
      await apiClient.post<ApiResponse<PaymentOrder>>('/payments/orders', {
        plan_price_id: planPriceId,
        ...(couponCode ? { coupon_code: couponCode } : {}),
      }),
    ),

  orderStatus: async (orderId: string) =>
    unwrap(
      await apiClient.get<ApiResponse<PurchaseResult>>(
        `/payments/orders/${orderId}`,
      ),
    ),

  /** Development server only: stands in for the payment provider's page. */
  mockCheckout: async (orderId: string, succeed: boolean) =>
    unwrap(
      await apiClient.post<ApiResponse<CheckoutResult>>(
        `/payments/orders/${orderId}/mock-checkout`,
        { succeed },
      ),
    ),

  /** The server checks the result with the provider before anything unlocks. */
  verify: async (orderId: string, result: CheckoutResult) =>
    unwrap(
      await apiClient.post<ApiResponse<PurchaseResult>>('/payments/verify', {
        order_id: orderId,
        ...result,
      }),
    ),
};
