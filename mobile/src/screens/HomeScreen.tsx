import React from 'react';
import { ScreenContainer, AppText, Card } from '../components';
import { spacing } from '../theme';

export function HomeScreen() {
  return (
    <ScreenContainer>
      <AppText variant="displayMd">Welcome to Nissi Matrimonial</AppText>
      <Card style={{ marginTop: spacing.lg }}>
        <AppText variant="subheading">Your matches will appear here</AppText>
        <AppText variant="body" style={{ marginTop: spacing.xs }}>
          This is a foundation placeholder — matchmaking lands in a future
          sprint.
        </AppText>
      </Card>
    </ScreenContainer>
  );
}
