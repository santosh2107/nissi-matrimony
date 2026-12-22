import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { ProfileDetailScreen } from '../screens/discover/ProfileDetailScreen';
import { InterestsScreen } from '../screens/interests/InterestsScreen';
import { colors } from '../theme';
import { InterestsStackParamList } from './types';

const Stack = createNativeStackNavigator<InterestsStackParamList>();

/** The Interests tab: interests, connections, the shortlist and their profiles. */
export function InterestsNavigator() {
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
        name="InterestsHome"
        component={InterestsScreen}
        options={{ headerShown: false }}
      />
      <Stack.Screen name="ProfileDetail" component={ProfileDetailScreen} />
    </Stack.Navigator>
  );
}
