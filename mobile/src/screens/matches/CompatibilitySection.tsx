import React, { useCallback, useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { AppButton, AppText, Card } from '../../components';
import {
  MatchFeedback,
  MatchOutcome,
  MatchScore,
  matchService,
  normalizeApiError,
} from '../../services/api';
import { colors, spacing } from '../../theme';

const OUTCOMES: Record<MatchOutcome, { label: string; color: string }> = {
  match: { label: 'Matches', color: colors.success },
  partial: { label: 'Partly', color: colors.warning },
  no_match: { label: 'Does not match', color: colors.error },
  not_stated: { label: 'No preference', color: colors.textSecondary },
  missing: { label: 'Not given', color: colors.textSecondary },
};

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; score: MatchScore };

/** How well another member fits the viewer's preferences, factor by factor. */
export function CompatibilitySection({ profileId }: { profileId: string }) {
  const [state, setState] = useState<State>({ status: 'loading' });
  const [sending, setSending] = useState(false);

  const load = useCallback(async () => {
    setState({ status: 'loading' });
    try {
      setState({ status: 'ready', score: await matchService.score(profileId) });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, [profileId]);

  useEffect(() => {
    load();
  }, [load]);

  if (state.status === 'loading') {
    return (
      <Card>
        <AppText color={colors.textSecondary}>Working out your match…</AppText>
      </Card>
    );
  }
  if (state.status === 'error') {
    return (
      <Card style={styles.card}>
        <AppText color={colors.textSecondary}>
          Could not load your match: {state.message}
        </AppText>
        <AppButton label="Try again" variant="outline" onPress={load} />
      </Card>
    );
  }

  const { score } = state;
  // Pressing the chosen answer again takes it back.
  const answer = async (choice: MatchFeedback) => {
    const next = score.feedback === choice ? null : choice;
    setSending(true);
    try {
      await matchService.giveFeedback(profileId, next);
      setState({ status: 'ready', score: { ...score, feedback: next } });
    } catch {
      // The buttons keep showing the saved answer, so the member can try again.
    } finally {
      setSending(false);
    }
  };

  return (
    <Card style={styles.card}>
      <AppText variant="subheading">Your match</AppText>
      <AppText variant="displayMd" color={colors.primary}>
        {score.score === null ? 'Not enough details' : `${score.score}%`}
      </AppText>
      {!score.meets_your_must_haves && (
        <AppText color={colors.warning}>
          This profile misses one of your must-haves.
        </AppText>
      )}
      {score.factors.map(factor => (
        <View key={factor.factor} style={styles.factor}>
          <View style={styles.factorTitle}>
            <AppText variant="bodyStrong" style={styles.factorLabel}>
              {factor.label}
            </AppText>
            <AppText variant="caption" color={OUTCOMES[factor.outcome].color}>
              {OUTCOMES[factor.outcome].label}
            </AppText>
          </View>
          <AppText variant="caption" color={colors.textSecondary}>
            {factor.reason}
          </AppText>
        </View>
      ))}
      <AppText variant="caption" color={colors.textSecondary}>
        {score.note}
      </AppText>
      <View style={styles.actions}>
        <AppButton
          // The chosen answer is filled in; the label stays the same so it fits.
          label="Good match"
          variant={score.feedback === 'good_match' ? 'primary' : 'outline'}
          onPress={() => answer('good_match')}
          disabled={sending}
          style={styles.action}
        />
        <AppButton
          label="Not interested"
          variant={score.feedback === 'not_interested' ? 'primary' : 'outline'}
          onPress={() => answer('not_interested')}
          disabled={sending}
          style={styles.action}
        />
      </View>
      {score.feedback === 'not_interested' && (
        <AppText variant="caption" color={colors.textSecondary}>
          This profile will not be suggested to you again.
        </AppText>
      )}
    </Card>
  );
}

const styles = StyleSheet.create({
  card: {
    gap: spacing.sm,
  },
  factor: {
    gap: spacing.xs,
  },
  factorTitle: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: spacing.md,
  },
  factorLabel: {
    flexShrink: 1,
  },
  actions: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  action: {
    flex: 1,
    // Half-width buttons: less side padding keeps each label on one line.
    paddingHorizontal: spacing.sm,
  },
});
