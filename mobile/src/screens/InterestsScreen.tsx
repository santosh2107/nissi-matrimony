import React from 'react';
import { ScreenContainer, AppText, Card } from '../components';
import { spacing } from '../theme';

export function InterestsScreen() {
  return (
    <ScreenContainer>
      <AppText variant="displayMd">Interests</AppText>
      <Card style={{ marginTop: spacing.lg }}>
        <AppText variant="subheading">Sent &amp; received interests</AppText>
        <AppText variant="body" style={{ marginTop: spacing.xs }}>
          Interest requests land in a future sprint.
        </AppText>
      </Card>
    </ScreenContainer>
  );
}
