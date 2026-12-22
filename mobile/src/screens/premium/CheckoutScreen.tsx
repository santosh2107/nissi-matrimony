import React, { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { AppButton, AppText, AppTextInput, Card } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import {
  billingService,
  durationLabel,
  formatMoney,
  PaymentOrder,
  PurchaseResult,
} from '../../services/api';
import { ProfileStackParamList } from '../../navigation/types';
import { colors, spacing } from '../../theme';
import { formErrorOf } from '../profile/StepLayout';
import { formatDate } from './PremiumScreen';

type Props = NativeStackScreenProps<ProfileStackParamList, 'Checkout'>;

type Phase =
  | { step: 'start' }
  | { step: 'pay'; order: PaymentOrder }
  | { step: 'done'; result: PurchaseResult };

/** Buy one duration of a plan: the price comes from the server, and the
 * membership starts only after the server confirms the payment. */
export function CheckoutScreen({ route, navigation }: Props) {
  const { planName, priceId } = route.params;
  const [phase, setPhase] = useState<Phase>({ step: 'start' });
  const [coupon, setCoupon] = useState('');
  const { submit, isSubmitting, errors } = useSubmit();
  const error = formErrorOf(errors);

  const placeOrder = () =>
    submit(async () => {
      const order = await billingService.createOrder(
        priceId,
        coupon.trim() || null,
      );
      setPhase({ step: 'pay', order });
    });

  const payForTesting = (order: PaymentOrder, succeed: boolean) =>
    submit(async () => {
      const paid = await billingService.mockCheckout(order.id, succeed);
      setPhase({
        step: 'done',
        result: await billingService.verify(order.id, paid),
      });
    });

  const checkAgain = (orderId: string) =>
    submit(async () => {
      setPhase({
        step: 'done',
        result: await billingService.orderStatus(orderId),
      });
    });

  return (
    <SafeAreaView edges={['left', 'right']} style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <AppText variant="displayMd">{planName}</AppText>
        {phase.step === 'start' && (
          <Card style={styles.card}>
            <AppTextInput
              label="Coupon code (optional)"
              value={coupon}
              onChangeText={setCoupon}
              autoCapitalize="characters"
              autoCorrect={false}
              error={errors.fields.coupon_code}
            />
            <AppButton
              label="Continue to payment"
              loading={isSubmitting}
              disabled={isSubmitting}
              onPress={placeOrder}
            />
          </Card>
        )}
        {phase.step === 'pay' && (
          <Pay
            order={phase.order}
            busy={isSubmitting}
            onTestPayment={succeed => payForTesting(phase.order, succeed)}
          />
        )}
        {phase.step === 'done' && (
          <Outcome
            result={phase.result}
            busy={isSubmitting}
            onCheckAgain={() => checkAgain(phase.result.order.id)}
            onTryAgain={() => setPhase({ step: 'start' })}
            onFinish={() => navigation.navigate('Premium')}
          />
        )}
        {!!error && <AppText color={colors.error}>{error}</AppText>}
      </ScrollView>
    </SafeAreaView>
  );
}

function Line({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.line}>
      <AppText color={colors.textSecondary}>{label}</AppText>
      <AppText variant="bodyStrong">{value}</AppText>
    </View>
  );
}

function Pay({
  order,
  busy,
  onTestPayment,
}: {
  order: PaymentOrder;
  busy: boolean;
  onTestPayment: (succeed: boolean) => void;
}) {
  const money = (paise: number) => formatMoney(paise, order.currency);
  return (
    <>
      <Card style={styles.card}>
        <Line label="Duration" value={durationLabel(order.duration_months)} />
        <Line label="Price" value={money(order.amount_paise)} />
        {order.discount_paise > 0 && (
          <Line label="Coupon" value={`− ${money(order.discount_paise)}`} />
        )}
        <Line label="To pay" value={money(order.payable_paise)} />
        <AppText variant="caption" color={colors.textSecondary}>
          Prices include tax.
        </AppText>
      </Card>
      {order.provider === 'mock' ? (
        <Card style={styles.card}>
          <AppText variant="subheading">Test payment</AppText>
          <AppText color={colors.textSecondary}>
            This is a development server. No money is taken.
          </AppText>
          <AppButton
            label={`Pay ${money(order.payable_paise)} (test)`}
            loading={busy}
            disabled={busy}
            onPress={() => onTestPayment(true)}
          />
          <AppButton
            label="Decline (test)"
            variant="outline"
            disabled={busy}
            onPress={() => onTestPayment(false)}
          />
        </Card>
      ) : (
        <Card style={styles.card}>
          <AppText color={colors.textSecondary}>
            Online payment is not available in this version of the app yet.
          </AppText>
        </Card>
      )}
    </>
  );
}

function Outcome({
  result,
  busy,
  onCheckAgain,
  onTryAgain,
  onFinish,
}: {
  result: PurchaseResult;
  busy: boolean;
  onCheckAgain: () => void;
  onTryAgain: () => void;
  onFinish: () => void;
}) {
  if (result.status === 'paid') {
    const subscription = result.subscription;
    return (
      <Card style={styles.card}>
        <AppText variant="subheading" color={colors.success}>
          Payment received
        </AppText>
        {subscription && (
          <AppText>
            {subscription.state === 'upcoming'
              ? `Your ${
                  subscription.plan_name
                } membership starts on ${formatDate(subscription.starts_at)}.`
              : `Your ${
                  subscription.plan_name
                } membership is active until ${formatDate(
                  subscription.ends_at,
                )}.`}
          </AppText>
        )}
        <AppButton label="Done" onPress={onFinish} />
      </Card>
    );
  }
  if (result.status === 'pending') {
    return (
      <Card style={styles.card}>
        <AppText variant="subheading">Waiting for confirmation</AppText>
        <AppText color={colors.textSecondary}>
          We have not heard from the payment service yet. Your membership starts
          as soon as it confirms the payment.
        </AppText>
        <AppButton
          label="Check again"
          loading={busy}
          disabled={busy}
          onPress={onCheckAgain}
        />
      </Card>
    );
  }
  return (
    <Card style={styles.card}>
      <AppText variant="subheading" color={colors.error}>
        Payment failed
      </AppText>
      <AppText color={colors.textSecondary}>
        No money was taken for this membership. You can try again.
      </AppText>
      <AppButton label="Try again" onPress={onTryAgain} />
    </Card>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    padding: spacing.md,
    gap: spacing.md,
  },
  card: {
    gap: spacing.sm,
  },
  line: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
});
