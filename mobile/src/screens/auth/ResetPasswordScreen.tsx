import React, { useState } from 'react';
import { Alert } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { AppButton, AppTextInput, FormScreen } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { AuthStackParamList } from '../../navigation/types';
import { authService } from '../../services/api';
import { ResendCode } from './ResendCode';

type Props = NativeStackScreenProps<AuthStackParamList, 'ResetPassword'>;

export function ResetPasswordScreen({ navigation, route }: Props) {
  const { challenge, identifier } = route.params;
  const { submit, isSubmitting, errors } = useSubmit();
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');

  return (
    <FormScreen
      title="Choose a new password"
      subtitle={`If ${identifier} is registered, we have sent it a 6-digit code.`}
      error={errors.message}>
      <AppTextInput
        label="6-digit code"
        value={code}
        onChangeText={text => setCode(text.replace(/\D/g, ''))}
        error={errors.fields.code}
        keyboardType="number-pad"
        autoComplete="sms-otp"
        maxLength={6}
      />
      <AppTextInput
        label="New password"
        helperText="At least 8 characters, with a letter and a number"
        value={password}
        onChangeText={setPassword}
        error={errors.fields.new_password}
        secureTextEntry
        autoCapitalize="none"
        autoComplete="new-password"
      />
      <AppButton
        label="Save password"
        disabled={code.length !== 6 || !password}
        loading={isSubmitting}
        onPress={() =>
          submit(async () => {
            await authService.resetPassword(
              challenge.challenge_id,
              code,
              password,
            );
            Alert.alert('Password changed', 'Sign in with your new password.');
            navigation.popTo('Login');
          })
        }
      />
      <ResendCode challenge={challenge} />
    </FormScreen>
  );
}
