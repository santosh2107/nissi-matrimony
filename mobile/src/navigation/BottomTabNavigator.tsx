import React from 'react';
import { StyleSheet } from 'react-native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { colors, typography } from '../theme';
import { AppText } from '../components';
import { DiscoverNavigator } from './DiscoverNavigator';
import { HomeNavigator } from './HomeNavigator';
import { InterestsNavigator } from './InterestsNavigator';
import { useChat } from '../store/ChatContext';
import { ChatNavigator } from './ChatNavigator';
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
  const { unreadTotal } = useChat();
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
      <Tab.Screen name="Home" component={HomeNavigator} />
      <Tab.Screen name="Discover" component={DiscoverNavigator} />
      <Tab.Screen name="Interests" component={InterestsNavigator} />
      <Tab.Screen
        name="Chat"
        component={ChatNavigator}
        options={{
          tabBarBadge: unreadTotal
            ? unreadTotal > 99
              ? '99+'
              : unreadTotal
            : undefined,
          tabBarBadgeStyle: { backgroundColor: colors.primary },
        }}
      />
      <Tab.Screen name="Profile" component={ProfileNavigator} />
    </Tab.Navigator>
  );
}
