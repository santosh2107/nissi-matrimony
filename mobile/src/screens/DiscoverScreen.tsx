import React from 'react';
import { ScreenContainer, AppText, Card } from '../components';
import { spacing } from '../theme';

export function DiscoverScreen() {
  return (
    <ScreenContainer>
      <AppText variant="displayMd">Discover</AppText>
      <Card style={{ marginTop: spacing.lg }}>
        <AppText variant="subheading">Browse profiles</AppText>
        <AppText variant="body" style={{ marginTop: spacing.xs }}>
          Profile discovery and smart matchmaking land in a future sprint.
        </AppText>
      </Card>
    </ScreenContainer>
  );
}
