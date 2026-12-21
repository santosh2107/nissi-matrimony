import React, { useEffect, useState } from 'react';
import { ScreenContainer, AppText, Card } from '../components';
import { colors, spacing } from '../theme';
import { fetchHealth, normalizeApiError, HealthStatus } from '../services/api';

type LoadState =
  | { status: 'loading' }
  | { status: 'success'; health: HealthStatus }
  | { status: 'error'; message: string };

export function ProfileScreen() {
  const [state, setState] = useState<LoadState>({ status: 'loading' });

  useEffect(() => {
    let isMounted = true;

    fetchHealth()
      .then(response => {
        if (!isMounted) {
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
        if (isMounted) {
          setState({ status: 'error', message: normalizeApiError(error).message });
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  return (
    <ScreenContainer>
      <AppText variant="displayMd">Profile</AppText>
      <Card style={{ marginTop: spacing.lg }}>
        <AppText variant="subheading">Backend connectivity</AppText>
        {state.status === 'loading' && (
          <AppText variant="body" style={{ marginTop: spacing.xs }}>
            Checking backend health…
          </AppText>
        )}
        {state.status === 'success' && (
          <AppText
            variant="body"
            color={colors.success}
            style={{ marginTop: spacing.xs }}>
            Database: {state.health.database} · Cache: {state.health.cache}
          </AppText>
        )}
        {state.status === 'error' && (
          <AppText
            variant="body"
            color={colors.error}
            style={{ marginTop: spacing.xs }}>
            Unable to reach backend: {state.message}
          </AppText>
        )}
      </Card>
    </ScreenContainer>
  );
}
