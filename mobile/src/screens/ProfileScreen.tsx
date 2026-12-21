import React, { useCallback, useEffect, useState } from 'react';
import {
  ScreenContainer,
  AppText,
  Card,
  ErrorState,
  LoadingState,
} from '../components';
import { colors, spacing } from '../theme';
import { fetchHealth, normalizeApiError, HealthStatus } from '../services/api';

type LoadState =
  | { status: 'loading' }
  | { status: 'success'; health: HealthStatus }
  | { status: 'error'; message: string };

export function ProfileScreen() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let isCurrent = true;

    fetchHealth()
      .then(response => {
        if (!isCurrent) {
          return;
        }
        if (response.success && response.data) {
          setState({ status: 'success', health: response.data });
        } else {
          setState({
            status: 'error',
            message: response.error?.message ?? 'Unknown error',
          });
        }
      })
      .catch(error => {
        if (isCurrent) {
          setState({ status: 'error', message: normalizeApiError(error).message });
        }
      });

    return () => {
      isCurrent = false;
    };
  }, [attempt]);

  const retry = useCallback(() => {
    setState({ status: 'loading' });
    setAttempt(previous => previous + 1);
  }, []);

  return (
    <ScreenContainer>
      <AppText variant="displayMd">Profile</AppText>
      <Card style={{ marginTop: spacing.lg }}>
        <AppText variant="subheading">Backend connectivity</AppText>
        {state.status === 'loading' && (
          <LoadingState message="Checking backend health…" />
        )}
        {state.status === 'success' && (
          <AppText
            variant="body"
            color={
              state.health.database === 'up' && state.health.cache === 'up'
                ? colors.success
                : colors.warning
            }
            style={{ marginTop: spacing.xs }}>
            Database: {state.health.database} · Cache: {state.health.cache}
          </AppText>
        )}
        {state.status === 'error' && (
          <ErrorState
            title="Unable to reach backend"
            message={state.message}
            onRetry={retry}
          />
        )}
      </Card>
    </ScreenContainer>
  );
}
