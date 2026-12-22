import React from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { SplashScreen } from '../screens/SplashScreen';
import { useAuth } from '../store/AuthContext';
import { ChatProvider } from '../store/ChatContext';
import { ProfileProvider } from '../store/ProfileContext';
import { AuthNavigator } from './AuthNavigator';
import { BottomTabNavigator } from './BottomTabNavigator';

export function RootNavigator() {
  const { state, restore } = useAuth();

  if (state.status === 'restoring' || state.status === 'unreachable') {
    return (
      <SplashScreen
        onRetry={state.status === 'unreachable' ? restore : undefined}
      />
    );
  }
  return (
    <NavigationContainer>
      {state.status === 'signedIn' ? (
        <ProfileProvider key={state.user.id}>
          <ChatProvider>
            <BottomTabNavigator />
          </ChatProvider>
        </ProfileProvider>
      ) : (
        <AuthNavigator />
      )}
    </NavigationContainer>
  );
}
