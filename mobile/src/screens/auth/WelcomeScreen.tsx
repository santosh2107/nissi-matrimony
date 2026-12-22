import React from 'react';
import { StyleSheet, View } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { AppButton, BrandLogo, ScreenContainer } from '../../components';
import { AuthStackParamList } from '../../navigation/types';
import { spacing } from '../../theme';
import { GoogleSignInButton } from './GoogleSignInButton';

type Props = NativeStackScreenProps<AuthStackParamList, 'Welcome'>;

export function WelcomeScreen({ navigation }: Props) {
  return (
    <ScreenContainer
      style={styles.container}
      edges={['top', 'bottom', 'left', 'right']}
    >
      <View style={styles.intro}>
        <BrandLogo />
      </View>
      <AppButton
        label="Create account"
        onPress={() => navigation.navigate('Register')}
      />
      <AppButton
        label="Sign in"
        variant="outline"
        onPress={() => navigation.navigate('Login')}
      />
      <GoogleSignInButton
        onRegistrationRequired={googleIdToken =>
          navigation.navigate('CompleteRegistration', { googleIdToken })
        }
      />
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: spacing.md,
    padding: spacing.lg,
  },
  intro: {
    flex: 1,
    justifyContent: 'center',
    gap: spacing.sm,
  },
});
