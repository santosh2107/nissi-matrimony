import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppText,
  Card,
  ErrorState,
  LoadingState,
  ProgressBar,
} from '../../components';
import { HomeStackParamList } from '../../navigation/types';
import {
  Dashboard,
  normalizeApiError,
  notificationService,
} from '../../services/api';
import { colors, radius, spacing } from '../../theme';
import { formatDate } from '../premium/PremiumScreen';
import { openDeepLink } from './deepLinks';

type Props = NativeStackScreenProps<HomeStackParamList, 'Dashboard'>;

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; dashboard: Dashboard };

/** Counts for the member's activity, each opening the list it summarises. */
export function DashboardScreen({ navigation }: Props) {
  const [state, setState] = useState<State>({ status: 'loading' });
  const [refreshing, setRefreshing] = useState(false);

  const fetchDashboard = useCallback(async () => {
    try {
      setState({
        status: 'ready',
        dashboard: await notificationService.dashboard(),
      });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  const reload = useCallback(async () => {
    setState({ status: 'loading' });
    await fetchDashboard();
  }, [fetchDashboard]);

  useEffect(() => {
    reload();
  }, [reload]);

  // Counts change while the member is elsewhere; refresh quietly on return.
  const shown = useRef(false);
  useEffect(
    () =>
      navigation.addListener('focus', () => {
        if (!shown.current) {
          shown.current = true;
          return;
        }
        fetchDashboard();
      }),
    [navigation, fetchDashboard],
  );

  const refresh = async () => {
    setRefreshing(true);
    await fetchDashboard();
    setRefreshing(false);
  };

  if (state.status === 'loading') {
    return <LoadingState message="Loading your dashboard…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load your dashboard"
        message={state.message}
        onRetry={reload}
      />
    );
  }

  const { dashboard } = state;
  const go = (link: string) => openDeepLink(navigation, link);
  const plan = dashboard.membership.current[0];
  const verification = dashboard.verification;

  return (
    <SafeAreaView edges={['left', 'right']} style={styles.screen}>
      <ScrollView
        contentContainerStyle={styles.content}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={refresh}
            colors={[colors.primary]}
          />
        }
      >
        <AppText variant="displayMd">Your dashboard</AppText>

        <Card style={styles.card}>
          <AppText variant="subheading">Profile</AppText>
          {dashboard.profile.has_profile ? (
            <>
              <AppText color={colors.textSecondary}>
                {dashboard.profile.profile_id} ·{' '}
                {statusLabel(dashboard.profile.status)}
              </AppText>
              <ProgressBar
                percent={dashboard.profile.completion}
                label="Profile completion"
              />
              <AppText variant="caption" color={colors.textSecondary}>
                {dashboard.profile.completion}% complete
              </AppText>
            </>
          ) : (
            <AppText color={colors.textSecondary}>
              Create your profile to start receiving matches.
            </AppText>
          )}
        </Card>

        <View style={styles.grid}>
          <Stat
            label="Matches"
            value={dashboard.matches.recommended}
            onPress={() => go('matches')}
          />
          <Stat
            label="New matches"
            value={dashboard.matches.new}
            onPress={() => go('matches')}
          />
          <Stat
            label="Interests received"
            value={dashboard.interests.received_pending}
            onPress={() => go('interests')}
          />
          <Stat
            label="Interests sent"
            value={dashboard.interests.sent_pending}
            onPress={() => go('interests')}
          />
          <Stat
            label="Connections"
            value={dashboard.connections}
            onPress={() => go('connections')}
          />
          <Stat
            label="Shortlisted"
            value={dashboard.shortlisted}
            onPress={() => go('interests')}
          />
          <Stat
            label={`Profile views (${dashboard.profile_views_days} days)`}
            value={dashboard.profile_views}
          />
          <Stat
            label="Unread messages"
            value={dashboard.unread_messages}
            onPress={() => go('chat')}
          />
          <Stat
            label="Notifications"
            value={dashboard.unread_notifications}
            onPress={() => navigation.navigate('Notifications')}
          />
        </View>

        <Card style={styles.card}>
          <AppText variant="subheading">Membership</AppText>
          <AppText color={colors.textSecondary}>
            {plan
              ? `${plan.plan_name} until ${formatDate(plan.ends_at)}`
              : 'Free membership'}
          </AppText>
          {dashboard.membership.entitlements.visibility_boost && (
            <AppText color={colors.success}>Profile boost is on</AppText>
          )}
          <Pressable accessibilityRole="button" onPress={() => go('premium')}>
            <AppText color={colors.primary}>See plans ›</AppText>
          </Pressable>
        </Card>

        <Card style={styles.card}>
          <AppText variant="subheading">Verification</AppText>
          <Check label="Phone" done={verification.phone_verified} />
          <Check label="Email" done={verification.email_verified} />
          <Check
            label={`Identity${idSuffix(verification.id_status)}`}
            done={verification.id_verified}
          />
          {!verification.id_verified && (
            <Pressable
              accessibilityRole="button"
              onPress={() => go('verification')}
            >
              <AppText color={colors.primary}>Verify your identity ›</AppText>
            </Pressable>
          )}
        </Card>
      </ScrollView>
    </SafeAreaView>
  );
}

function statusLabel(status: string | null): string {
  switch (status) {
    case 'approved':
      return 'Approved';
    case 'pending_approval':
      return 'Waiting for approval';
    case 'rejected':
      return 'Needs changes';
    default:
      return 'Draft';
  }
}

function idSuffix(status: string | null): string {
  if (status === 'pending') {
    return ' (under review)';
  }
  return status === 'rejected' ? ' (not approved)' : '';
}

function Stat({
  label,
  value,
  onPress,
}: {
  label: string;
  value: number;
  onPress?: () => void;
}) {
  return (
    <Pressable
      accessibilityRole={onPress ? 'button' : 'text'}
      accessibilityLabel={`${label}: ${value}`}
      disabled={!onPress}
      onPress={onPress}
      style={({ pressed }) => [styles.stat, pressed && styles.pressed]}
    >
      <AppText variant="heading" color={colors.primary}>
        {value}
      </AppText>
      <AppText variant="caption" color={colors.textSecondary}>
        {label}
      </AppText>
    </Pressable>
  );
}

function Check({ label, done }: { label: string; done: boolean }) {
  return (
    <View style={styles.check}>
      <AppText>{label}</AppText>
      <AppText color={done ? colors.success : colors.textSecondary}>
        {done ? 'Verified' : 'Not verified'}
      </AppText>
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
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.sm,
  },
  stat: {
    flexBasis: '45%',
    flexGrow: 1,
    gap: spacing.xs,
    padding: spacing.md,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
  },
  pressed: {
    opacity: 0.7,
  },
  check: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
});
