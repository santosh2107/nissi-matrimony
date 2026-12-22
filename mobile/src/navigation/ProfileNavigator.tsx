import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { ProfileScreen } from '../screens/ProfileScreen';
import { AboutScreen } from '../screens/profile/AboutScreen';
import { BasicDetailsScreen } from '../screens/profile/BasicDetailsScreen';
import { EducationCareerScreen } from '../screens/profile/EducationCareerScreen';
import { FamilyScreen } from '../screens/profile/FamilyScreen';
import { LifestyleScreen } from '../screens/profile/LifestyleScreen';
import { LocationScreen } from '../screens/profile/LocationScreen';
import { PhotosScreen } from '../screens/profile/PhotosScreen';
import { PreferencesScreen } from '../screens/profile/PreferencesScreen';
import { PreviewScreen } from '../screens/profile/PreviewScreen';
import { PrivacyScreen } from '../screens/profile/PrivacyScreen';
import { BlockedMembersScreen } from '../screens/connections/BlockedMembersScreen';
import { VerificationScreen } from '../screens/profile/VerificationScreen';
import { CheckoutScreen } from '../screens/premium/CheckoutScreen';
import { PaymentHistoryScreen } from '../screens/premium/PaymentHistoryScreen';
import { NotificationSettingsScreen } from '../screens/profile/NotificationSettingsScreen';
import { InfoPageScreen } from '../screens/profile/InfoPageScreen';
import { PremiumScreen } from '../screens/premium/PremiumScreen';
import { colors } from '../theme';
import { ProfileStackParamList } from './types';

const Stack = createNativeStackNavigator<ProfileStackParamList>();

/** The Profile tab: an overview, then one screen per profile section. */
export function ProfileNavigator() {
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
        name="ProfileHome"
        component={ProfileScreen}
        options={{ headerShown: false }}
      />
      <Stack.Screen name="BasicDetails" component={BasicDetailsScreen} />
      <Stack.Screen name="Location" component={LocationScreen} />
      <Stack.Screen name="EducationCareer" component={EducationCareerScreen} />
      <Stack.Screen name="Family" component={FamilyScreen} />
      <Stack.Screen name="Lifestyle" component={LifestyleScreen} />
      <Stack.Screen name="About" component={AboutScreen} />
      <Stack.Screen name="Photos" component={PhotosScreen} />
      <Stack.Screen name="Preferences" component={PreferencesScreen} />
      <Stack.Screen name="Preview" component={PreviewScreen} />
      <Stack.Screen name="Privacy" component={PrivacyScreen} />
      <Stack.Screen name="BlockedMembers" component={BlockedMembersScreen} />
      <Stack.Screen name="Verification" component={VerificationScreen} />
      <Stack.Screen name="Premium" component={PremiumScreen} />
      <Stack.Screen name="Checkout" component={CheckoutScreen} />
      <Stack.Screen name="PaymentHistory" component={PaymentHistoryScreen} />
      <Stack.Screen
        name="NotificationSettings"
        component={NotificationSettingsScreen}
      />
      <Stack.Screen name="InfoPage" component={InfoPageScreen} />
    </Stack.Navigator>
  );
}
