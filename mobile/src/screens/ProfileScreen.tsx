import React from 'react';
import { Alert, StyleSheet } from 'react-native';
import { AppButton, AppText, Card, ScreenContainer } from '../components';
import { useSubmit } from '../hooks/useSubmit';
import { useAuth } from '../store/AuthContext';
import { colors, spacing } from '../theme';

export function ProfileScreen() {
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
    <ScreenContainer style={styles.container}>
      <AppText variant="displayMd">Profile</AppText>
      <Card>
        <AppText variant="caption" color={colors.textSecondary}>
          Signed in as
        </AppText>
        <AppText variant="subheading">{user?.phone ?? user?.email}</AppText>
      </Card>
      <AppButton
        label="Sign out"
        disabled={isSubmitting}
        onPress={() => submit(() => signOut())}
      />
      <AppButton
        label="Sign out on all devices"
        variant="outline"
        disabled={isSubmitting}
        onPress={() => submit(() => signOut(true))}
      />
      <AppButton
        label="Delete account"
        variant="outline"
        disabled={isSubmitting}
        onPress={confirmDeletion}
      />
      {!!errors.message && (
        <AppText color={colors.error}>{errors.message}</AppText>
      )}
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: spacing.md,
  },
});
