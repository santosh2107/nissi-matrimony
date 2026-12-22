import React, { useCallback, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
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
  Entitlements,
  formatMoney,
  MySubscription,
  normalizeApiError,
  Plan,
  PlanCatalogue,
  PlanFeatures,
} from '../../services/api';
import { ProfileStackParamList } from '../../navigation/types';
import { colors, spacing } from '../../theme';

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; catalogue: PlanCatalogue; mine: MySubscription };

type Navigation = NativeStackNavigationProp<ProfileStackParamList>;

export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function interestsLabel(limit: number): string {
  return limit === 0 ? 'Unlimited interests' : `${limit} interests a day`;
}

/** What the member has now, and the plans on sale. */
export function PremiumScreen() {
  const navigation = useNavigation<Navigation>();
  const [state, setState] = useState<State>({ status: 'loading' });

  const load = useCallback(async () => {
    try {
      const [catalogue, mine] = await Promise.all([
        billingService.plans(),
        billingService.mine(),
      ]);
      setState({ status: 'ready', catalogue, mine });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  // Coming back from a purchase shows the new membership.
  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  if (state.status === 'loading') {
    return <LoadingState message="Loading plans…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load plans"
        message={state.message}
        onRetry={load}
      />
    );
  }

  const { catalogue, mine } = state;
  return (
    <SafeAreaView edges={['left', 'right']} style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <AppText variant="displayMd">Premium</AppText>
        <Membership mine={mine} />
        <AppText variant="overline" color={colors.textSecondary}>
          PLANS
        </AppText>
        {catalogue.plans.length === 0 ? (
          <EmptyState
            title="No plans on sale yet"
            message="Please check again later."
          />
        ) : (
          catalogue.plans.map(plan => (
            <PlanCard
              key={plan.id}
              plan={plan}
              free={catalogue.free}
              onChoose={priceId =>
                navigation.navigate('Checkout', {
                  planName: plan.name,
                  priceId,
                })
              }
            />
          ))
        )}
        <AppButton
          label="Payment history"
          variant="outline"
          onPress={() => navigation.navigate('PaymentHistory')}
        />
      </ScrollView>
    </SafeAreaView>
  );
}

function Membership({ mine }: { mine: MySubscription }) {
  const { entitlements } = mine;
  return (
    <Card style={styles.card}>
      <AppText variant="subheading">
        {entitlements.premium ? 'Premium member' : 'Free membership'}
      </AppText>
      {mine.current.map(subscription => (
        <AppText key={subscription.id} color={colors.textSecondary}>
          {subscription.plan_name} ·{' '}
          {subscription.state === 'upcoming'
            ? `starts ${formatDate(subscription.starts_at)}`
            : `until ${formatDate(subscription.ends_at)}`}
        </AppText>
      ))}
      <FeatureList value={entitlements} />
    </Card>
  );
}

function FeatureList({ value }: { value: Entitlements }) {
  const rows: [string, boolean][] = [
    [interestsLabel(value.interests_per_day), true],
    ['Chat with connections', value.chat],
    ['See contact details members share', value.contact_access],
    ['Advanced search filters', value.advanced_search],
    ['Shown first in search', value.visibility_boost],
  ];
  return (
    <View style={styles.features}>
      {rows.map(([label, included]) => (
        <AppText
          key={label}
          color={included ? colors.textPrimary : colors.textDisabled}
        >
          {included ? '✓' : '–'} {label}
        </AppText>
      ))}
    </View>
  );
}

/** A plan adds to the free tier; it never takes anything away. */
function withFree(free: Entitlements, plan: PlanFeatures): Entitlements {
  const limit = plan.interests_per_day;
  return {
    premium: true,
    advanced_search: free.advanced_search || plan.advanced_search,
    visibility_boost: free.visibility_boost || plan.visibility_boost,
    chat: free.chat || plan.chat,
    contact_access: free.contact_access || plan.contact_access,
    interests_per_day:
      limit === null
        ? free.interests_per_day
        : limit === 0 || free.interests_per_day === 0
        ? 0
        : Math.max(limit, free.interests_per_day),
  };
}

function PlanCard({
  plan,
  free,
  onChoose,
}: {
  plan: Plan;
  free: Entitlements;
  onChoose: (priceId: string) => void;
}) {
  return (
    <Card style={styles.card}>
      <AppText variant="heading">{plan.name}</AppText>
      {!!plan.description && (
        <AppText color={colors.textSecondary}>{plan.description}</AppText>
      )}
      <FeatureList value={withFree(free, plan.features)} />
      {plan.prices.map(price => (
        <AppButton
          key={price.id}
          label={`${durationLabel(price.duration_months)} · ${formatMoney(
            price.amount_paise,
            price.currency,
          )}`}
          variant="secondary"
          onPress={() => onChoose(price.id)}
        />
      ))}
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
  features: {
    gap: spacing.xs,
  },
});
