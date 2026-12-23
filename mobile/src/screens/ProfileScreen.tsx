import React from 'react';
import { Alert, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  Avatar,
  Card,
  ErrorState,
  LoadingState,
  ProgressBar,
} from '../components';
import { useSubmit } from '../hooks/useSubmit';
import { ProfileStackParamList } from '../navigation/types';
import { mediaUrl, PageSlug, Profile } from '../services/api';
import { useAuth } from '../store/AuthContext';
import { useProfileState } from '../store/ProfileContext';
import { colors, spacing } from '../theme';
import { firstIncompleteStep, StepRoute, WIZARD_STEPS } from './profile/steps';

type Props = NativeStackScreenProps<ProfileStackParamList, 'ProfileHome'>;

const STATUS_TEXT: Record<Profile['status'], { text: string; color: string }> =
  {
    draft: {
      text: 'Not submitted yet. Complete your profile and submit it for approval.',
      color: colors.textSecondary,
    },
    pending_approval: {
      text: 'Waiting for approval. We will review it shortly.',
      color: colors.warning,
    },
    approved: {
      text: 'Approved.',
      color: colors.success,
    },
    rejected: {
      text: 'Not approved. Make the change below and submit again.',
      color: colors.error,
    },
  };

export function ProfileScreen({ navigation }: Props) {
  const { state, reload } = useProfileState();

  if (state.status === 'loading') {
    return <LoadingState message="Loading your profile…" />;
  }
  if (state.status === 'error') {
    return <ErrorState message={state.message} onRetry={reload} />;
  }

  const { profile } = state;
  const status = STATUS_TEXT[profile.status];
  const primary = profile.photos.find(photo => photo.is_primary);
  const isNew = profile.status === 'draft';
  const open = (route: StepRoute | 'Privacy', wizard = false) =>
    navigation.navigate(route, { wizard });

  return (
    <SafeAreaView edges={['top', 'left', 'right']} style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <AppText variant="displayMd">Profile</AppText>
        <Card style={styles.summary}>
          <View style={styles.header}>
            <Avatar
              size={72}
              uri={primary ? mediaUrl(primary.thumbnail_url) : undefined}
              initials={initialsOf(profile.full_name)}
              gender={profile.gender}
            />
            <View style={styles.headerText}>
              <AppText variant="subheading">
                {profile.full_name ?? 'Your profile'}
              </AppText>
              <AppText variant="caption" color={colors.textSecondary}>
                Profile ID {profile.profile_id}
              </AppText>
            </View>
          </View>
          <AppText variant="caption" color={colors.textSecondary}>
            {profile.completion}% complete
          </AppText>
          <ProgressBar
            percent={profile.completion}
            label="Profile completion"
          />
          <AppText color={status.color}>{status.text}</AppText>
          {!!profile.rejection_reason && (
            <AppText color={colors.error}>
              Reason: {profile.rejection_reason}
            </AppText>
          )}
          {profile.privacy.hide_profile ? (
            <AppText color={colors.warning}>
              Your profile is hidden. Change this in Privacy.
            </AppText>
          ) : (
            profile.status === 'approved' && (
              <AppText color={colors.textSecondary}>
                Members can now find and view your profile.
              </AppText>
            )
          )}
          {isNew && (
            <AppButton
              label={
                profile.completion === 0
                  ? 'Set up my profile'
                  : 'Continue setting up'
              }
              onPress={() =>
                open(firstIncompleteStep(profile.missing_for_submission), true)
              }
            />
          )}
        </Card>

        <AppText variant="overline" color={colors.textSecondary}>
          EDIT PROFILE
        </AppText>
        <Card style={styles.list}>
          {WIZARD_STEPS.map(step => (
            <ListItem
              key={step.route}
              label={step.title}
              onPress={() => open(step.route)}
            />
          ))}
          <ListItem label="Privacy" last onPress={() => open('Privacy')} />
        </Card>

        <AppText variant="overline" color={colors.textSecondary}>
          MEMBERSHIP
        </AppText>
        <Card style={styles.list}>
          <ListItem
            label="Premium plans"
            onPress={() => navigation.navigate('Premium')}
          />
          <ListItem
            label="Payment history"
            last
            onPress={() => navigation.navigate('PaymentHistory')}
          />
        </Card>

        <AppText variant="overline" color={colors.textSecondary}>
          NOTIFICATIONS
        </AppText>
        <Card style={styles.list}>
          <ListItem
            label="Notification settings"
            last
            onPress={() => navigation.navigate('NotificationSettings')}
          />
        </Card>

        <AppText variant="overline" color={colors.textSecondary}>
          SAFETY
        </AppText>
        <Card style={styles.list}>
          <ListItem
            label="Verification"
            onPress={() => navigation.navigate('Verification')}
          />
          <ListItem
            label="Blocked members"
            last
            onPress={() => navigation.navigate('BlockedMembers')}
          />
        </Card>

        <AppText variant="overline" color={colors.textSecondary}>
          HELP & INFORMATION
        </AppText>
        <Card style={styles.list}>
          {INFO_PAGES.map((page, index) => (
            <ListItem
              key={page.slug}
              label={page.title}
              last={index === INFO_PAGES.length - 1}
              onPress={() => navigation.navigate('InfoPage', page)}
            />
          ))}
        </Card>

        <AccountActions />
      </ScrollView>
    </SafeAreaView>
  );
}

const INFO_PAGES: { slug: PageSlug; title: string }[] = [
  { slug: 'about', title: 'About us' },
  { slug: 'faq', title: 'FAQs' },
  { slug: 'contact', title: 'Contact us' },
  { slug: 'terms', title: 'Terms of use' },
  { slug: 'privacy', title: 'Privacy policy' },
];

function initialsOf(name: string | null): string {
  const parts = (name ?? '').trim().split(/\s+/).filter(Boolean);
  return (parts[0]?.[0] ?? '?') + (parts[1]?.[0] ?? '');
}

function ListItem({
  label,
  onPress,
  danger = false,
  chevron = true,
  disabled = false,
  last = false,
}: {
  label: string;
  onPress: () => void;
  /** Red text, for harmful actions such as deleting the account. */
  danger?: boolean;
  /** Show the arrow; actions that do not open a screen leave it out. */
  chevron?: boolean;
  disabled?: boolean;
  /** The last row of a card draws no line under it. */
  last?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.item,
        last && styles.itemLast,
        (pressed || disabled) && styles.pressed,
      ]}
    >
      <AppText
        variant={danger ? 'bodyStrong' : 'body'}
        color={danger ? colors.error : colors.textPrimary}
      >
        {label}
      </AppText>
      {chevron && <AppText color={colors.textSecondary}>›</AppText>}
    </Pressable>
  );
}

function AccountActions() {
  const { state, signOut, deleteAccount } = useAuth();
  const { submit, isSubmitting, errors } = useSubmit();
  const user = state.status === 'signedIn' ? state.user : null;

  const confirmDeletion = () =>
    Alert.alert(
      'Delete your account?',
      'This cannot be undone. You will be signed out on every device and cannot sign in to this account again.',
      [
        { text: 'Keep account', style: 'cancel' },
        {
          text: 'Delete account',
          style: 'destructive',
          onPress: () => submit(deleteAccount),
        },
      ],
    );

  return (
    <>
      <AppText variant="overline" color={colors.textSecondary}>
        ACCOUNT
      </AppText>
      <Card style={styles.list}>
        <View style={styles.signedIn}>
          <AppText variant="caption" color={colors.textSecondary}>
            Signed in as
          </AppText>
          <AppText variant="bodyStrong">{user?.phone ?? user?.email}</AppText>
        </View>
        <ListItem
          label="Sign out"
          chevron={false}
          disabled={isSubmitting}
          onPress={() => submit(() => signOut())}
        />
        <ListItem
          label="Sign out on all devices"
          chevron={false}
          disabled={isSubmitting}
          onPress={() => submit(() => signOut(true))}
        />
        <ListItem
          label="Delete account"
          danger
          chevron={false}
          last
          disabled={isSubmitting}
          onPress={confirmDeletion}
        />
      </Card>
      {!!errors.message && (
        <AppText color={colors.error}>{errors.message}</AppText>
      )}
    </>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    gap: spacing.md,
    padding: spacing.md,
  },
  summary: {
    gap: spacing.sm,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
  },
  headerText: {
    flex: 1,
  },
  list: {
    paddingVertical: 0,
  },
  item: {
    minHeight: 52,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderBottomWidth: 1,
    borderBottomColor: colors.divider,
  },
  itemLast: {
    borderBottomWidth: 0,
  },
  signedIn: {
    paddingVertical: spacing.md,
    gap: spacing.xs,
    borderBottomWidth: 1,
    borderBottomColor: colors.divider,
  },
  pressed: {
    opacity: 0.6,
  },
});
