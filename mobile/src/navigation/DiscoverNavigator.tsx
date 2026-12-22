import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { DiscoverHomeScreen } from '../screens/discover/DiscoverHomeScreen';
import { FiltersScreen } from '../screens/discover/FiltersScreen';
import { ProfileDetailScreen } from '../screens/discover/ProfileDetailScreen';
import { SavedSearchesScreen } from '../screens/discover/SavedSearchesScreen';
import { DiscoverProvider } from '../store/DiscoverContext';
import { colors } from '../theme';
import { DiscoverStackParamList } from './types';

const Stack = createNativeStackNavigator<DiscoverStackParamList>();

/** The Discover tab: results, filters, saved searches and profile details. */
export function DiscoverNavigator() {
  return (
    <DiscoverProvider>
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
          name="DiscoverHome"
          component={DiscoverHomeScreen}
          options={{ headerShown: false }}
        />
        <Stack.Screen name="Filters" component={FiltersScreen} />
        <Stack.Screen name="SavedSearches" component={SavedSearchesScreen} />
        <Stack.Screen name="ProfileDetail" component={ProfileDetailScreen} />
      </Stack.Navigator>
    </DiscoverProvider>
  );
}
