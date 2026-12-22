import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { ConversationScreen } from '../screens/chat/ConversationScreen';
import { ConversationsScreen } from '../screens/chat/ConversationsScreen';
import { ProfileDetailScreen } from '../screens/discover/ProfileDetailScreen';
import { colors } from '../theme';
import { ChatStackParamList } from './types';

const Stack = createNativeStackNavigator<ChatStackParamList>();

/** The Chat tab: conversations with connections, and their profiles. */
export function ChatNavigator() {
  return (
    <Stack.Navigator
      screenOptions={{
        title: '',
        headerShadowVisible: false,
        headerTintColor: colors.primary,
        headerStyle: { backgroundColor: colors.background },
        contentStyle: { backgroundColor: colors.background },
      }}
    >
      <Stack.Screen
        name="Conversations"
        component={ConversationsScreen}
        options={{ headerShown: false }}
      />
      <Stack.Screen name="Conversation" component={ConversationScreen} />
      <Stack.Screen name="ProfileDetail" component={ProfileDetailScreen} />
    </Stack.Navigator>
  );
}
