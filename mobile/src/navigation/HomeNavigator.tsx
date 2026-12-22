import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { ProfileDetailScreen } from '../screens/discover/ProfileDetailScreen';
import { MatchesScreen } from '../screens/matches/MatchesScreen';
import { MatchSettingsScreen } from '../screens/matches/MatchSettingsScreen';
import { colors } from '../theme';
import { HomeStackParamList } from './types';

const Stack = createNativeStackNavigator<HomeStackParamList>();

/** The Home tab: the member's matches, their settings and profile details. */
export function HomeNavigator() {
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
        name="Matches"
        component={MatchesScreen}
        options={{ headerShown: false }}
      />
      <Stack.Screen name="MatchSettings" component={MatchSettingsScreen} />
      <Stack.Screen name="ProfileDetail" component={ProfileDetailScreen} />
    </Stack.Navigator>
  );
}
