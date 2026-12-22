import React, { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import {
  AppText,
  Card,
  Checkbox,
  ErrorState,
  LoadingState,
} from '../../components';
import {
  normalizeApiError,
  NotificationKind,
  NotificationPreference,
  notificationService,
  PreferenceChannel,
} from '../../services/api';
import { colors, spacing } from '../../theme';

const LABELS: Record<NotificationKind, string> = {
  interest_received: 'Interests received',
  interest_accepted: 'Interests accepted',
  message_received: 'New messages',
  profile_viewed: 'Profile views',
  new_matches: 'Daily matches',
  verification_approved: 'Verification approved',
  verification_rejected: 'Verification not approved',
  payment_received: 'Payments',
  subscription_expiring: 'Membership ending',
  announcement: 'News from Nissi Matrimony',
};

const CHANNELS: { channel: PreferenceChannel; label: string }[] = [
  { channel: 'in_app', label: 'In the app' },
  { channel: 'push', label: 'Push' },
  { channel: 'email', label: 'Email' },
];

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; preferences: NotificationPreference[] };

/** Which notices the member gets, and how. Each change is saved at once. */
export function NotificationSettingsScreen() {
  const [state, setState] = useState<State>({ status: 'loading' });
  const [saveError, setSaveError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setState({ status: 'loading' });
    try {
      setState({
        status: 'ready',
        preferences: await notificationService.preferences(),
      });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const change = async (
    kind: NotificationKind,
    channel: PreferenceChannel,
    value: boolean,
  ) => {
    setSaveError(null);
    try {
      setState({
        status: 'ready',
        preferences: await notificationService.setPreference(
          kind,
          channel,
          value,
        ),
      });
    } catch (error) {
      setSaveError(normalizeApiError(error).message);
    }
  };

  if (state.status === 'loading') {
    return <LoadingState message="Loading notification settings…" />;
  }
  if (state.status === 'error') {
    return (
      <ErrorState
        title="Could not load notification settings"
        message={state.message}
        onRetry={load}
      />
    );
  }
  return (
    <SafeAreaView edges={['left', 'right']} style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <AppText variant="displayMd">Notifications</AppText>
        <AppText color={colors.textSecondary}>
          Notices never show who viewed you or what a message says.
        </AppText>
        {!!saveError && <AppText color={colors.error}>{saveError}</AppText>}
        {state.preferences.map(preference => (
          <Card key={preference.kind} style={styles.card}>
            <AppText variant="subheading">{LABELS[preference.kind]}</AppText>
            <View style={styles.channels}>
              {CHANNELS.map(({ channel, label }) => (
                <Checkbox
                  key={channel}
                  label={label}
                  checked={preference[channel]}
                  onChange={value => change(preference.kind, channel, value)}
                />
              ))}
            </View>
          </Card>
        ))}
      </ScrollView>
    </SafeAreaView>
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
  channels: {
    gap: spacing.xs,
  },
});
