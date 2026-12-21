import React from 'react';
import { StyleSheet } from 'react-native';
import {
  AppText,
  ErrorState,
  LoadingState,
  ScreenContainer,
} from '../components';
import { colors, spacing } from '../theme';

interface SplashScreenProps {
  /** Given when the saved session could not be checked. */
  onRetry?: () => void;
}

export function SplashScreen({ onRetry }: SplashScreenProps) {
  return (
    <ScreenContainer style={styles.container}>
      <AppText variant="displayLg" color={colors.primary}>
        Nissi Matrimonial
      </AppText>
      {onRetry ? (
        <ErrorState
          title="Unable to connect"
          message="Check your internet connection and try again."
          onRetry={onRetry}
        />
      ) : (
        <LoadingState />
      )}
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.lg,
  },
});
