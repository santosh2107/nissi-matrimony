import React, { useState } from 'react';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppTextInput,
  ChoiceChips,
  FormScreen,
} from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { AuthStackParamList } from '../../navigation/types';
import { authService } from '../../services/api';
import { useAuth } from '../../store/AuthContext';

type Props = NativeStackScreenProps<AuthStackParamList, 'Login'>;

const METHODS = [
  { value: 'otp', label: 'One-time code' },
  { value: 'password', label: 'Password' },
] as const;

export function LoginScreen({ navigation }: Props) {
  const { signIn } = useAuth();
  const { submit, isSubmitting, errors } = useSubmit();
  const [method, setMethod] = useState<'otp' | 'password'>('otp');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');

  const isComplete =
    !!identifier.trim() && (method === 'otp' || password.length > 0);

  const handleSubmit = () =>
    submit(async () => {
      if (method === 'password') {
        await signIn(await authService.login(identifier, password));
        return;
      }
      const challenge = await authService.sendLoginOtp(identifier);
      navigation.navigate('Otp', { challenge, identifier: identifier.trim() });
    });

  return (
    <FormScreen title="Sign in" error={errors.message}>
      <ChoiceChips
        label="Sign in with"
        options={METHODS}
        value={method}
        onChange={setMethod}
      />
      <AppTextInput
        label="Mobile number or email"
        value={identifier}
        onChangeText={setIdentifier}
        error={errors.fields.identifier}
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete="username"
        keyboardType="email-address"
      />
      {method === 'password' && (
        <AppTextInput
          label="Password"
          value={password}
          onChangeText={setPassword}
          error={errors.fields.password}
          secureTextEntry
          autoCapitalize="none"
          autoComplete="current-password"
        />
      )}
      <AppButton
        label={method === 'otp' ? 'Send code' : 'Sign in'}
        disabled={!isComplete}
        loading={isSubmitting}
        onPress={handleSubmit}
      />
      {method === 'password' && (
        <AppButton
          label="Forgot password?"
          variant="outline"
          onPress={() => navigation.navigate('ForgotPassword')}
        />
      )}
    </FormScreen>
  );
}
