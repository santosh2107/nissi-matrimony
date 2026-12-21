import React from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { SplashScreen } from '../screens/SplashScreen';
import { useAuth } from '../store/AuthContext';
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
      {state.status === 'signedIn' ? <BottomTabNavigator /> : <AuthNavigator />}
    </NavigationContainer>
  );
}
