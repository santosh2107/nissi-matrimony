/**
 * @format
 */

import React from 'react';
import ReactTestRenderer from 'react-test-renderer';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { AppButton, AppTextInput } from '../components';
import { ProfileStackParamList } from '../navigation/types';
import { CheckoutScreen } from '../screens/premium/CheckoutScreen';
import { PaymentHistoryScreen } from '../screens/premium/PaymentHistoryScreen';
import { PremiumScreen } from '../screens/premium/PremiumScreen';
import {
  apiClient,
  formatMoney,
  Invoice,
  MySubscription,
  PaymentOrder,
  PaymentRecord,
  PlanCatalogue,
  PurchaseResult,
} from '../services/api';

const { act } = ReactTestRenderer;

const FREE = {
  premium: false,
  advanced_search: false,
  visibility_boost: false,
  chat: true,
  contact_access: true,
  interests_per_day: 10,
};

const CATALOGUE: PlanCatalogue = {
  free: FREE,
  advanced_search_filters: ['income_ranges'],
  plans: [
    {
      id: 'plan-1',
      code: 'gold',
      name: 'Gold',
      description: 'For serious seekers',
      features: {
        advanced_search: true,
        visibility_boost: true,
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
        },
        {
          id: 'price-3',
          duration_months: 3,
          amount_paise: 129900,
          currency: 'INR',
        },
      ],
    },
  ],
};

const FREE_MEMBER: MySubscription = {
  entitlements: FREE,
  current: [],
  history: [],
};

const ORDER: PaymentOrder = {
  id: 'order-1',
  status: 'created',
  plan_name: 'Gold',
  duration_months: 3,
  amount_paise: 129900,
  discount_paise: 12990,
  payable_paise: 116910,
  currency: 'INR',
  provider: 'mock',
  provider_order_id: 'mock_order_1',
  provider_key: null,
  failure_reason: null,
  expires_at: '2026-12-22T12:30:00Z',
  created_at: '2026-12-22T12:00:00Z',
};

const SUBSCRIPTION = {
  id: 'sub-1',
  plan_name: 'Gold',
  duration_months: 3,
  status: 'active',
  state: 'active' as const,
  starts_at: '2026-12-22T12:01:00Z',
  ends_at: '2027-03-22T12:01:00Z',
  ended_at: null,
};

const PAID: PurchaseResult = {
  status: 'paid',
  order: { ...ORDER, status: 'paid' },
  subscription: SUBSCRIPTION,
};

const PAYMENT: PaymentRecord = {
  id: 'pay-1',
  plan_name: 'Gold',
  duration_months: 3,
  amount_paise: 116910,
  currency: 'INR',
  provider: 'mock',
  method: 'mock',
  captured_at: '2026-12-22T12:01:00Z',
  invoice_number: 'NM-INV-2026-000001',
  refunded_paise: 0,
  refunds: [],
};

const INVOICE: Invoice = {
  number: 'NM-INV-2026-000001',
  issued_at: '2026-12-22T12:01:00Z',
  billed_to: 'Rahul Mathew',
  profile_code: 'NM1001',
  plan_name: 'Gold',
  duration_months: 3,
  amount_paise: 129900,
  discount_paise: 12990,
  total_paise: 116910,
  tax_percent: 18,
  tax_paise: 17834,
  taxable_paise: 99076,
  currency: 'INR',
  provider: 'mock',
  provider_payment_id: 'mock_pay_1',
  refunded_paise: 0,
};

const Stack = createNativeStackNavigator<ProfileStackParamList>();
let app: ReactTestRenderer.ReactTestRenderer;
const screenText = () => JSON.stringify(app.toJSON());
const reply = (data: unknown) => ({ data: { data } });

async function launch(initial: keyof ProfileStackParamList = 'Premium') {
  await act(async () => {
    app = ReactTestRenderer.create(
      <NavigationContainer>
        <Stack.Navigator initialRouteName={initial}>
          <Stack.Screen name="Premium" component={PremiumScreen} />
          <Stack.Screen name="Checkout" component={CheckoutScreen} />
          <Stack.Screen
            name="PaymentHistory"
            component={PaymentHistoryScreen}
          />
        </Stack.Navigator>
      </NavigationContainer>,
    );
  });
}

async function press(label: string) {
  const [target] = app.root
    .findAllByType(AppButton)
    .filter(node => String(node.props.label).startsWith(label));
  expect(target).toBeDefined();
  await act(async () => {
    await target.props.onPress();
  });
}

function serve(routes: Record<string, unknown>) {
  return jest.spyOn(apiClient, 'get').mockImplementation(async url => {
    if (!(url in routes)) {
      throw new Error(`Unexpected GET ${url}`);
    }
    return reply(routes[url]);
  });
}

beforeEach(() => {
  jest.useFakeTimers();
  jest.restoreAllMocks();
});

afterEach(async () => {
  await act(async () => app?.unmount());
  jest.useRealTimers();
});

test('money is shown in rupees', () => {
  expect(formatMoney(49900, 'INR')).toBe('₹499.00');
  expect(formatMoney(150, 'USD')).toBe('USD 1.50');
});

test('a member buys a plan and the server confirms it', async () => {
  serve({ '/plans': CATALOGUE, '/subscriptions/me': FREE_MEMBER });
  const post = jest
    .spyOn(apiClient, 'post')
    .mockResolvedValueOnce(reply(ORDER))
    .mockResolvedValueOnce(
      reply({ provider_payment_id: 'mock_pay_1', signature: 'sig' }),
    )
    .mockResolvedValueOnce(reply(PAID));
  await launch();

  let text = screenText();
  expect(text).toContain('Free membership');
  expect(text).toContain('Unlimited interests');
  expect(text).toContain('3 months · ₹1299.00');

  await press('3 months');
  const [coupon] = app.root.findAllByType(AppTextInput);
  await act(async () => coupon.props.onChangeText('welcome10 '));
  await press('Continue to payment');
  // Only the plan's price and the coupon are sent: the server sets the amount.
  expect(post).toHaveBeenNthCalledWith(1, '/payments/orders', {
    plan_price_id: 'price-3',
    coupon_code: 'welcome10',
  });
  text = screenText();
  expect(text).toContain('₹1169.10');
  expect(text).toContain('No money is taken');

  await press('Pay ₹1169.10 (test)');
  expect(post).toHaveBeenNthCalledWith(
    2,
    '/payments/orders/order-1/mock-checkout',
    { succeed: true },
  );
  expect(post).toHaveBeenNthCalledWith(3, '/payments/verify', {
    order_id: 'order-1',
    provider_payment_id: 'mock_pay_1',
    signature: 'sig',
  });
  expect(screenText()).toContain('Payment received');
});

test('a declined payment can be tried again and a pending one checked', async () => {
  const get = serve({
    '/plans': CATALOGUE,
    '/subscriptions/me': FREE_MEMBER,
    '/payments/orders/order-1': PAID,
  });
  jest
    .spyOn(apiClient, 'post')
    .mockResolvedValueOnce(reply(ORDER))
    .mockResolvedValueOnce(reply({ provider_payment_id: 'p', signature: 's' }))
    .mockResolvedValueOnce(
      reply({ status: 'failed', order: ORDER, subscription: null }),
    )
    .mockResolvedValueOnce(reply(ORDER))
    .mockResolvedValueOnce(reply({ provider_payment_id: 'p', signature: 's' }))
    .mockResolvedValueOnce(
      reply({ status: 'pending', order: ORDER, subscription: null }),
    );
  await launch();
  await press('1 month');
  await press('Continue to payment');
  await press('Decline (test)');
  expect(screenText()).toContain('Payment failed');

  await press('Try again');
  await press('Continue to payment');
  await press('Pay ₹');
  expect(screenText()).toContain('Waiting for confirmation');
  await press('Check again');
  expect(get).toHaveBeenCalledWith('/payments/orders/order-1');
  expect(screenText()).toContain('Payment received');
});

test('payment history shows the invoice on request', async () => {
  serve({
    '/payments/history': [PAYMENT],
    '/payments/pay-1/invoice': INVOICE,
  });
  await launch('PaymentHistory');
  expect(screenText()).toContain('₹1169.10');
  await press('Show invoice');
  const text = screenText();
  expect(text).toContain('NM-INV-2026-000001');
  expect(text).toContain('Tax (18%)');
  expect(text).toContain('Rahul Mathew');
});

test('an empty history says so', async () => {
  serve({ '/payments/history': [] });
  await launch('PaymentHistory');
  expect(screenText()).toContain('No payments yet');
});
