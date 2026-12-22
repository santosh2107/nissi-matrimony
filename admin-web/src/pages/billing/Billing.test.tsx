import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { apiClient, toPaise } from '../../services/api';
import { Coupons } from './Coupons';
import { Payments } from './Payments';
import { Plans } from './Plans';

const envelope = (data: unknown, meta?: object) => ({
  data: { success: true, data, error: null, meta },
});

const FREE = {
  premium: false,
  advanced_search: false,
  visibility_boost: false,
  chat: true,
  contact_access: true,
  interests_per_day: 10,
};

const PLAN = {
  id: 'plan-1',
  code: 'gold',
  name: 'Gold',
  description: null,
  sort_order: 0,
  is_active: false,
  features: {
    advanced_search: true,
    visibility_boost: false,
    chat: false,
    contact_access: false,
    interests_per_day: 0,
  },
  prices: [
    {
      id: 'price-1',
      duration_months: 1,
      amount_paise: 49900,
      currency: 'INR',
      is_active: true,
      created_at: '2026-12-22T00:00:00Z',
    },
  ],
  created_at: '2026-12-22T00:00:00Z',
  updated_at: '2026-12-22T00:00:00Z',
};

const PLANS = { free: FREE, durations: [1, 3, 12], currency: 'INR', plans: [PLAN] };

const PAYMENT = {
  id: 'pay-1',
  plan_name: 'Gold',
  duration_months: 1,
  amount_paise: 49900,
  currency: 'INR',
  provider: 'mock',
  method: 'mock',
  captured_at: '2026-12-22T10:00:00Z',
  invoice_number: 'NM-INV-2026-000001',
  refunded_paise: 0,
  refunds: [],
  user_id: 'u-1',
  profile_code: 'NM1001',
  order_id: 'o-1',
  provider_payment_id: 'mock_pay_1',
  discount_paise: 0,
  coupon_code: null,
  subscription_id: 'sub-1',
  subscription_status: 'active',
};

const SUMMARY = {
  payments: 1,
  collected_paise: 49900,
  refunded_paise: 0,
  net_paise: 49900,
  currency: 'INR',
};

describe('billing', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('turns rupees into paise and refuses nonsense', () => {
    expect(toPaise('499')).toBe(49900);
    expect(toPaise('499.5')).toBe(49950);
    expect(toPaise('')).toBeNull();
    expect(toPaise('-1')).toBeNull();
    expect(toPaise('abc')).toBeNull();
  });

  it('shows plans and adds a price in rupees', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(PLANS));
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(envelope(PLAN));
    render(<Plans />);

    expect(await screen.findByText('₹499.00')).toBeInTheDocument();
    expect(screen.getByText(/Switched off/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Duration'), { target: { value: '3' } });
    fireEvent.change(screen.getByLabelText(/Price \(INR/), { target: { value: '1299' } });
    fireEvent.click(screen.getByText('Set price'));
    await vi.waitFor(() =>
      expect(post).toHaveBeenCalledWith('/admin/plans/plan-1/prices', {
        duration_months: 3,
        amount_paise: 129900,
      }),
    );
  });

  it('a plan with a bad price shows the problem instead of sending it', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope(PLANS));
    const post = vi.spyOn(apiClient, 'post');
    render(<Plans />);
    await screen.findByText('₹499.00');
    fireEvent.click(screen.getByText('Set price'));
    expect(await screen.findByText('Enter a price in rupees')).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it('reports payments with totals and refunds part of one', async () => {
    const get = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue(envelope([PAYMENT], { page: 1, page_size: 20, total: 1, summary: SUMMARY }));
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(envelope(PAYMENT));
    render(<Payments />);

    expect(await screen.findByText(/NM1001/)).toBeInTheDocument();
    expect(get).toHaveBeenCalledWith('/admin/payments', { params: { page: 1, page_size: 20 } });
    fireEvent.change(screen.getByLabelText(/Refund amount/), { target: { value: '100' } });
    fireEvent.click(screen.getByText('Refund'));
    expect(await screen.findByText('Give a reason for the refund')).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText('Reason'), { target: { value: 'Duplicate purchase' } });
    fireEvent.click(screen.getByText('Refund'));
    await vi.waitFor(() =>
      expect(post).toHaveBeenCalledWith('/admin/payments/pay-1/refunds', {
        amount_paise: 10000,
        reason: 'Duplicate purchase',
        end_subscription: false,
      }),
    );
  });

  it('lists coupons and creates one', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue(envelope([]));
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(envelope({}));
    render(<Coupons />);
    expect(await screen.findByText('No coupons yet.')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Code'), { target: { value: 'WELCOME10' } });
    fireEvent.change(screen.getByLabelText('Percent'), { target: { value: '10' } });
    fireEvent.change(screen.getByLabelText(/Uses allowed/), { target: { value: '100' } });
    fireEvent.click(screen.getByText('Create coupon'));
    await vi.waitFor(() =>
      expect(post).toHaveBeenCalledWith('/admin/coupons', {
        code: 'WELCOME10',
        kind: 'percent',
        value: 10,
        plan_id: null,
        max_redemptions: 100,
        valid_until: null,
      }),
    );
  });
});
