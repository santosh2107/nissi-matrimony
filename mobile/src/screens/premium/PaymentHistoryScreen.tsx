import React, { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import {
  AppButton,
  AppText,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
} from '../../components';
import {
  billingService,
  durationLabel,
  formatMoney,
  Invoice,
  normalizeApiError,
  PaymentRecord,
} from '../../services/api';
import { colors, spacing } from '../../theme';
import { formatDate } from './PremiumScreen';

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; payments: PaymentRecord[] };

/** Payments, refunds and invoices. */
export function PaymentHistoryScreen() {
  const [state, setState] = useState<State>({ status: 'loading' });

  const load = useCallback(async () => {
    setState({ status: 'loading' });
    try {
      setState({ status: 'ready', payments: await billingService.history() });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (state.status === 'loading') {
    return <LoadingState message="Loading payments…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load payments"
        message={state.message}
        onRetry={load}
      />
    );
  }
  if (state.payments.length === 0) {
    return (
      <EmptyState
        title="No payments yet"
        message="Plans you buy and their invoices appear here."
      />
    );
  }
  return (
    <SafeAreaView edges={['left', 'right']} style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <AppText variant="displayMd">Payment history</AppText>
        {state.payments.map(payment => (
          <PaymentCard key={payment.id} payment={payment} />
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}

function PaymentCard({ payment }: { payment: PaymentRecord }) {
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const money = (paise: number) => formatMoney(paise, payment.currency);

  const showInvoice = async () => {
    setLoading(true);
    setError(null);
    try {
      setInvoice(await billingService.invoice(payment.id));
    } catch (failure) {
      setError(normalizeApiError(failure).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card style={styles.card}>
      <View style={styles.line}>
        <AppText variant="subheading">{payment.plan_name}</AppText>
        <AppText variant="bodyStrong">{money(payment.amount_paise)}</AppText>
      </View>
      <AppText color={colors.textSecondary}>
        {durationLabel(payment.duration_months)} ·{' '}
        {formatDate(payment.captured_at)}
      </AppText>
      {payment.refunded_paise > 0 && (
        <AppText color={colors.warning}>
          Refunded {money(payment.refunded_paise)}
        </AppText>
      )}
      {invoice ? (
        <InvoiceDetails invoice={invoice} />
      ) : (
        !!payment.invoice_number && (
          <AppButton
            label="Show invoice"
            variant="outline"
            loading={loading}
            disabled={loading}
            onPress={showInvoice}
          />
        )
      )}
      {!!error && <AppText color={colors.error}>{error}</AppText>}
    </Card>
  );
}

function InvoiceDetails({ invoice }: { invoice: Invoice }) {
  const money = (paise: number) => formatMoney(paise, invoice.currency);
  const rows: [string, string][] = [
    ['Invoice', invoice.number],
    ['Date', formatDate(invoice.issued_at)],
    ['Billed to', invoice.billed_to ?? '—'],
    ['Profile ID', invoice.profile_code ?? '—'],
    ['Price', money(invoice.amount_paise)],
    ['Discount', money(invoice.discount_paise)],
    ['Taxable value', money(invoice.taxable_paise)],
    [`Tax (${invoice.tax_percent}%)`, money(invoice.tax_paise)],
    ['Total paid', money(invoice.total_paise)],
    ['Payment reference', invoice.provider_payment_id],
  ];
  return (
    <View style={styles.invoice}>
      {rows.map(([label, value]) => (
        <View key={label} style={styles.line}>
          <AppText variant="caption" color={colors.textSecondary}>
            {label}
          </AppText>
          <AppText variant="caption">{value}</AppText>
        </View>
      ))}
    </View>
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
    gap: spacing.sm,
  },
  invoice: {
    gap: spacing.xs,
    paddingTop: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.divider,
  },
});
