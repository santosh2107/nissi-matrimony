import React from 'react';
import { StyleSheet } from 'react-native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { colors, typography } from '../theme';
import { AppText } from '../components';
import { HomeScreen } from '../screens/HomeScreen';
import { DiscoverNavigator } from './DiscoverNavigator';
import { InterestsScreen } from '../screens/InterestsScreen';
import { ChatScreen } from '../screens/ChatScreen';
import { ProfileNavigator } from './ProfileNavigator';
import { BottomTabParamList } from './types';

const Tab = createBottomTabNavigator<BottomTabParamList>();

const TAB_GLYPHS: Record<keyof BottomTabParamList, string> = {
  Home: '⌂',
  Discover: '◎',
  Interests: '♥',
  Chat: '✉',
  Profile: '●',
};

const styles = StyleSheet.create({
  tabIcon: {
    fontSize: 18,
  },
});

function TabIcon({
  routeName,
  color,
}: {
  routeName: keyof BottomTabParamList;
  color: string;
}) {
  return (
    <AppText color={color} style={styles.tabIcon}>
      {TAB_GLYPHS[routeName]}
    </AppText>
  );
}

export function BottomTabNavigator() {
  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        headerShown: false,
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.textSecondary,
        tabBarStyle: { borderTopColor: colors.border },
        tabBarLabelStyle: typography.overline,
        // react-navigation's render-prop API requires this inline; TabIcon itself is stable.
        // eslint-disable-next-line react/no-unstable-nested-components
        tabBarIcon: ({ color }) => (
          <TabIcon
            routeName={route.name as keyof BottomTabParamList}
            color={color}
          />
        ),
      })}
    >
      <Tab.Screen name="Home" component={HomeScreen} />
      <Tab.Screen name="Discover" component={DiscoverNavigator} />
      <Tab.Screen name="Interests" component={InterestsScreen} />
      <Tab.Screen name="Chat" component={ChatScreen} />
      <Tab.Screen name="Profile" component={ProfileNavigator} />
    </Tab.Navigator>
  );
}
