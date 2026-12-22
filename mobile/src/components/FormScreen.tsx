import React, { PropsWithChildren } from 'react';
import { KeyboardAvoidingView, ScrollView, StyleSheet } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { colors, spacing } from '../theme';
import { AppText } from './AppText';

interface FormScreenProps extends PropsWithChildren {
  title: string;
  subtitle?: string;
  /** Failure of the form as a whole; field errors go on the fields. */
  error?: string;
  /**
   * Set when a navigation header and the tab bar already sit above and below
   * the screen, so the safe-area padding is not added a second time.
   */
  belowHeader?: boolean;
}

const ALL_EDGES = ['top', 'right', 'bottom', 'left'] as const;
const SIDE_EDGES = ['right', 'left'] as const;

/** Scrollable screen that keeps the focused field above the keyboard. */
export function FormScreen({
  title,
  subtitle,
  error,
  belowHeader = false,
  children,
}: FormScreenProps) {
  return (
    <SafeAreaView
      style={styles.fill}
      edges={belowHeader ? SIDE_EDGES : ALL_EDGES}
    >
      <KeyboardAvoidingView behavior="padding" style={styles.fill}>
        <ScrollView
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
        >
          <AppText variant="displayMd">{title}</AppText>
          {!!subtitle && (
            <AppText color={colors.textSecondary}>{subtitle}</AppText>
          )}
          {children}
          {!!error && (
            <AppText color={colors.error} accessibilityLiveRegion="polite">
              {error}
            </AppText>
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  fill: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    flexGrow: 1,
    gap: spacing.md,
    padding: spacing.lg,
  },
});
