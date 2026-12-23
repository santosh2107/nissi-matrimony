import React, { useCallback, useEffect, useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
import {
  AppButton,
  AppText,
  AppTextInput,
  Card,
  Checkbox,
  ChoiceChips,
  StarIcon,
} from '../../components';
import {
  chatService,
  connectionService,
  Contact,
  InterestAction,
  InterestBlocker,
  normalizeApiError,
  Relationship,
  ReportKind,
  ReportReason,
} from '../../services/api';
import { colors, spacing } from '../../theme';

type ReasonOptions =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; options: { value: ReportReason; label: string }[] };

/** Report reasons, from the list staff manage. */
export function ReportReasonField({
  kind,
  value,
  onChange,
}: {
  kind: ReportKind;
  value: ReportReason | null;
  onChange: (reason: ReportReason) => void;
}) {
  const [state, setState] = useState<ReasonOptions>({ status: 'loading' });

  const load = useCallback(async () => {
    setState({ status: 'loading' });
    try {
      const categories = await connectionService.reportCategories(kind);
      setState({
        status: 'ready',
        options: categories.map(c => ({ value: c.code, label: c.label })),
      });
    } catch (failure) {
      setState({
        status: 'error',
        message: normalizeApiError(failure).message,
      });
    }
  }, [kind]);

  useEffect(() => {
    load();
  }, [load]);

  if (state.status === 'loading') {
    return (
      <AppText variant="caption" color={colors.textSecondary}>
        Loading reasons…
      </AppText>
    );
  }
  if (state.status === 'error') {
    return (
      <View style={styles.reasonError}>
        <AppText color={colors.error}>{state.message}</AppText>
        <AppButton label="Try again" variant="outline" onPress={load} />
      </View>
    );
  }
  return (
    <ChoiceChips
      label="Reason"
      options={state.options}
      value={value}
      onChange={onChange}
    />
  );
}

const BLOCKER_TEXT: Record<InterestBlocker, string> = {
  pending: '',
  connected: '',
  declined_recently:
    'This member declined your interest. You can send another later.',
  daily_limit: 'You have reached your interest limit for today.',
  profile_not_approved:
    'You can send interests once your own profile is approved.',
  not_allowed: 'You cannot send an interest to this profile.',
};

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; relation: Relationship };

interface Props {
  profileId: string;
  name: string;
  /** Called after the member blocks this profile, which hides it. */
  onBlocked: () => void;
  /** Opens the chat with this connection. */
  onOpenChat: (conversationId: string) => void;
}

/** What the member can do with another member's profile. */
export function ProfileActions({
  profileId,
  name,
  onBlocked,
  onOpenChat,
}: Props) {
  const [state, setState] = useState<State>({ status: 'loading' });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [contact, setContact] = useState<Contact | null>(null);
  const [reporting, setReporting] = useState(false);

  const load = useCallback(async () => {
    try {
      setState({
        status: 'ready',
        relation: await connectionService.relationship(profileId),
      });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, [profileId]);

  useEffect(() => {
    load();
  }, [load]);

  /** Runs an action, shows its outcome and reloads the member's state. */
  const run = async (action: () => Promise<unknown>, done: string) => {
    setBusy(true);
    setNotice(null);
    try {
      await action();
      setNotice(done);
    } catch (error) {
      setNotice(normalizeApiError(error).message);
    } finally {
      setBusy(false);
    }
    await load();
  };

  if (state.status === 'loading') {
    return (
      <Card>
        <AppText color={colors.textSecondary}>Loading…</AppText>
      </Card>
    );
  }
  if (state.status === 'error') {
    return (
      <Card style={styles.card}>
        <AppText color={colors.textSecondary}>
          Could not load your options: {state.message}
        </AppText>
        <AppButton label="Try again" variant="outline" onPress={load} />
      </Card>
    );
  }

  const { relation } = state;
  const interest = relation.interest;
  const pending = interest?.status === 'pending' ? interest : null;
  const answer = (action: InterestAction, done: string) =>
    pending &&
    run(() => connectionService.answerInterest(pending.id, action), done);

  const confirmBlock = () =>
    Alert.alert(
      `Block ${name}?`,
      'You will not see each other anywhere, and any connection or pending interest between you ends. You can unblock later from Profile › Blocked members.',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Block',
          style: 'destructive',
          onPress: async () => {
            setBusy(true);
            try {
              await connectionService.block(profileId);
              onBlocked();
            } catch (error) {
              setNotice(normalizeApiError(error).message);
              setBusy(false);
            }
          },
        },
      ],
    );

  // A star with a word sits beside the main action, as on social apps; the
  // word keeps it clear to members who do not know the icon.
  const shortlist = (
    <AppButton
      label={relation.shortlisted ? 'Shortlisted' : 'Shortlist'}
      variant="outline"
      icon={
        <StarIcon
          color={relation.shortlisted ? colors.secondary : colors.primary}
          filled={relation.shortlisted}
        />
      }
      style={styles.shortlist}
      disabled={busy}
      onPress={() =>
        relation.shortlisted
          ? run(
              () => connectionService.removeFromShortlist(profileId),
              'Removed from your shortlist.',
            )
          : run(
              () => connectionService.addToShortlist(profileId),
              'Added to your shortlist. Only you can see it.',
            )
      }
    />
  );

  return (
    <Card style={styles.card}>
      <AppText variant="subheading">Interest</AppText>
      {relation.connection_id ? (
        <>
          <AppText color={colors.success}>You are connected.</AppText>
          <View style={styles.row}>
            <AppButton
              label="Send message"
              style={styles.grow}
              disabled={busy}
              onPress={() =>
                run(async () => {
                  onOpenChat((await chatService.start(profileId)).id);
                }, '')
              }
            />
            {shortlist}
          </View>
          {contact ? (
            <ContactDetails contact={contact} />
          ) : (
            <AppButton
              label="Show contact details"
              variant="outline"
              disabled={busy}
              onPress={() =>
                run(async () => {
                  setContact(await connectionService.contact(profileId));
                }, '')
              }
            />
          )}
        </>
      ) : pending?.direction === 'received' ? (
        <>
          <AppText>{name} has sent you an interest.</AppText>
          <View style={styles.row}>
            <AppButton
              label="Accept"
              style={styles.grow}
              disabled={busy}
              onPress={() =>
                answer('accept', 'Interest accepted. You are now connected.')
              }
            />
            <AppButton
              label="Decline"
              variant="outline"
              style={styles.grow}
              disabled={busy}
              onPress={() => answer('reject', 'Interest declined.')}
            />
          </View>
          <View style={styles.alone}>{shortlist}</View>
        </>
      ) : pending ? (
        <>
          <AppText>Interest sent. Waiting for a reply.</AppText>
          <View style={styles.row}>
            <AppButton
              label="Withdraw interest"
              variant="outline"
              style={styles.grow}
              disabled={busy}
              onPress={() => answer('withdraw', 'Interest withdrawn.')}
            />
            {shortlist}
          </View>
        </>
      ) : (
        <>
          <View style={styles.row}>
            <AppButton
              label="Send interest"
              style={styles.grow}
              loading={busy}
              disabled={busy || !relation.can_send_interest}
              onPress={() =>
                run(
                  () => connectionService.sendInterest(profileId),
                  'Interest sent.',
                )
              }
            />
            {shortlist}
          </View>
          {relation.interest_blocked_by ? (
            <AppText variant="caption" color={colors.textSecondary}>
              {BLOCKER_TEXT[relation.interest_blocked_by]}
            </AppText>
          ) : (
            relation.interests_left_today !== null && (
              <AppText variant="caption" color={colors.textSecondary}>
                {relation.interests_left_today} interests left today
              </AppText>
            )
          )}
        </>
      )}
      {!!notice && <AppText color={colors.primary}>{notice}</AppText>}

      {reporting ? (
        <ReportForm
          profileId={profileId}
          onCancel={() => setReporting(false)}
          onSent={blocked => {
            setReporting(false);
            if (blocked) {
              onBlocked();
            } else {
              setNotice('Thank you. Our team will review your report.');
            }
          }}
        />
      ) : (
        // Quiet links, apart from the main actions, so they are not tapped
        // by mistake; Block still asks before it acts.
        <View style={styles.safetyLinks}>
          <AppButton
            label="Report"
            variant="danger"
            disabled={busy}
            onPress={() => setReporting(true)}
          />
          <AppText color={colors.textDisabled}>·</AppText>
          <AppButton
            label="Block"
            variant="danger"
            disabled={busy}
            onPress={confirmBlock}
          />
        </View>
      )}
    </Card>
  );
}

function ContactDetails({ contact }: { contact: Contact }) {
  return (
    <View style={styles.contact}>
      <AppText variant="caption" color={colors.textSecondary}>
        Contact details
      </AppText>
      {!!contact.phone && <AppText selectable>{contact.phone}</AppText>}
      {!!contact.email && <AppText selectable>{contact.email}</AppText>}
      {!contact.phone && !contact.email && (
        <AppText color={colors.textSecondary}>
          No contact details given.
        </AppText>
      )}
    </View>
  );
}

function ReportForm({
  profileId,
  onCancel,
  onSent,
}: {
  profileId: string;
  onCancel: () => void;
  onSent: (blocked: boolean) => void;
}) {
  const [reason, setReason] = useState<ReportReason | null>(null);
  const [details, setDetails] = useState('');
  const [alsoBlock, setAlsoBlock] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const send = async () => {
    if (!reason) {
      setError('Choose a reason');
      return;
    }
    setSending(true);
    setError(null);
    try {
      await connectionService.report(profileId, reason, details, alsoBlock);
      onSent(alsoBlock);
    } catch (failure) {
      setError(normalizeApiError(failure).message);
      setSending(false);
    }
  };

  return (
    <View style={styles.report}>
      <AppText variant="subheading">Report this profile</AppText>
      <ReportReasonField kind="profile" value={reason} onChange={setReason} />
      <AppTextInput
        label="Details (optional)"
        value={details}
        onChangeText={setDetails}
        maxLength={1000}
        multiline
      />
      <Checkbox
        label="Also block this member"
        checked={alsoBlock}
        onChange={setAlsoBlock}
      />
      {!!error && <AppText color={colors.error}>{error}</AppText>}
      <View style={styles.row}>
        <AppButton
          label="Send report"
          style={styles.grow}
          loading={sending}
          disabled={sending}
          onPress={send}
        />
        <AppButton
          label="Cancel"
          variant="outline"
          style={styles.grow}
          disabled={sending}
          onPress={onCancel}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    gap: spacing.sm,
  },
  row: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  grow: {
    flex: 1,
    // Room for the label beside the Shortlist button on small phones.
    paddingHorizontal: spacing.sm,
  },
  shortlist: {
    paddingHorizontal: spacing.sm,
  },
  alone: {
    alignSelf: 'flex-start',
  },
  safetyLinks: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingTop: spacing.xs,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.divider,
  },
  contact: {
    gap: spacing.xs,
  },
  report: {
    gap: spacing.sm,
    paddingTop: spacing.sm,
  },
  reasonError: {
    gap: spacing.xs,
  },
});
