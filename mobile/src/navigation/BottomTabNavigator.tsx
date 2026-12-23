import React from 'react';
import { StyleSheet, View } from 'react-native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { colors, radius, spacing, typography } from '../theme';
import { ChatIcon, HeartIcon, HomeIcon, PersonIcon, SearchIcon } from '../components';
import { DiscoverNavigator } from './DiscoverNavigator';
import { HomeNavigator } from './HomeNavigator';
import { InterestsNavigator } from './InterestsNavigator';
import { useChat } from '../store/ChatContext';
import { ChatNavigator } from './ChatNavigator';
import { ProfileNavigator } from './ProfileNavigator';
import { BottomTabParamList } from './types';

const Tab = createBottomTabNavigator<BottomTabParamList>();

const TAB_ICONS: Record<keyof BottomTabParamList, typeof HomeIcon> = {
  Home: HomeIcon,
  Discover: SearchIcon,
  Interests: HeartIcon,
  Chat: ChatIcon,
  Profile: PersonIcon,
};

/** The tab's icon; the open tab sits on a soft plum pill. */
function TabIcon({
  routeName,
  color,
  focused,
}: {
  routeName: keyof BottomTabParamList;
  color: string;
  focused: boolean;
}) {
  const Icon = TAB_ICONS[routeName];
  return (
    <View style={[styles.iconPill, focused && styles.iconPillActive]}>
      <Icon color={color} />
    </View>
  );
}

export function BottomTabNavigator() {
  const { unreadTotal } = useChat();
  // Room for the phone's own navigation buttons under the bar.
  const insets = useSafeAreaInsets();
  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        headerShown: false,
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.textSecondary,
        tabBarStyle: [
          styles.bar,
          { height: BAR_HEIGHT + insets.bottom, paddingBottom: insets.bottom + spacing.xs },
        ],
        tabBarItemStyle: styles.item,
        tabBarLabelStyle: styles.label,
        // react-navigation's render-prop API requires this inline; TabIcon itself is stable.
        // eslint-disable-next-line react/no-unstable-nested-components
        tabBarIcon: ({ color, focused }) => (
          <TabIcon
            routeName={route.name as keyof BottomTabParamList}
            color={color}
            focused={focused}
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
          tabBarBadgeStyle: styles.badge,
        }}
      />
      <Tab.Screen name="Profile" component={ProfileNavigator} />
    </Tab.Navigator>
  );
}

const BAR_HEIGHT = 68;

const styles = StyleSheet.create({
  bar: {
    paddingTop: spacing.sm,
    borderTopWidth: 0,
    backgroundColor: colors.surface,
    // A soft lift above the screen instead of a hard line.
    elevation: 12,
    shadowColor: colors.textPrimary,
    shadowOpacity: 0.08,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: -2 },
  },
  item: {
    paddingVertical: spacing.xs,
  },
  label: {
    ...typography.caption,
    fontWeight: '600',
    marginTop: spacing.xs,
  },
  iconPill: {
    width: 56,
    height: 32,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  iconPillActive: {
    backgroundColor: colors.primaryLight,
  },
  badge: {
    backgroundColor: colors.primary,
  },
});
