import React from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { SplashScreen } from '../screens/SplashScreen';
import { useAuth } from '../store/AuthContext';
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
          <BottomTabNavigator />
        </ProfileProvider>
      ) : (
        <AuthNavigator />
      )}
    </NavigationContainer>
  );
}
