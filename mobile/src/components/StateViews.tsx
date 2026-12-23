import React from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { colors, radius, spacing } from '../theme';
import { AppButton } from './AppButton';
import { AppText } from './AppText';
import { HeartIcon } from './tabIcons';

interface LoadingStateProps {
  message?: string;
}

export function LoadingState({ message = 'Loading…' }: LoadingStateProps) {
  return (
    <View
      style={styles.container}
      accessibilityRole="progressbar"
      accessibilityLabel={message}>
      <ActivityIndicator color={colors.primary} size="large" />
      <AppText color={colors.textSecondary} style={styles.centered}>
        {message}
      </AppText>
    </View>
  );
}

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = 'Something went wrong',
  message,
  onRetry,
}: ErrorStateProps) {
  return (
    <View style={styles.container} accessibilityLiveRegion="polite">
      <View style={[styles.badge, styles.errorBadge]}>
        <AppText variant="displayMd" color={colors.error}>
          !
        </AppText>
      </View>
      <AppText
        variant="subheading"
        color={colors.error}
        style={styles.centered}>
        {title}
      </AppText>
      <AppText color={colors.textSecondary} style={styles.centered}>
        {message}
      </AppText>
      {onRetry && (
        <AppButton label="Try again" variant="outline" onPress={onRetry} />
      )}
    </View>
  );
}

interface EmptyStateProps {
  title: string;
  message?: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({
  title,
  message,
  actionLabel,
  onAction,
}: EmptyStateProps) {
  return (
    <View style={styles.container}>
      {/* A soft brand heart, so an empty list feels calm rather than broken. */}
      <View style={styles.badge}>
        <HeartIcon color={colors.primary} />
      </View>
      <AppText variant="subheading" style={styles.centered}>
        {title}
      </AppText>
      {!!message && (
        <AppText color={colors.textSecondary} style={styles.centered}>
          {message}
        </AppText>
      )}
      {!!actionLabel && onAction && (
        <AppButton label={actionLabel} onPress={onAction} />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.md,
    padding: spacing.lg,
  },
  centered: {
    textAlign: 'center',
  },
  badge: {
    width: 72,
    height: 72,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primaryLight,
    transform: [{ scale: 1.1 }],
  },
  errorBadge: {
    backgroundColor: colors.disabledBackground,
  },
});
