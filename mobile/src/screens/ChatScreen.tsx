import React from 'react';
import { ScreenContainer, AppText, Card } from '../components';
import { spacing } from '../theme';

export function ChatScreen() {
  return (
    <ScreenContainer>
      <AppText variant="displayMd">Chat</AppText>
      <Card style={{ marginTop: spacing.lg }}>
        <AppText variant="subheading">Conversations</AppText>
        <AppText variant="body" style={{ marginTop: spacing.xs }}>
          Real-time chat lands in a future sprint.
        </AppText>
      </Card>
    </ScreenContainer>
  );
}
