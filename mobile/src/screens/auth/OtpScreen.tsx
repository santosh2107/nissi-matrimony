import React, { useState } from 'react';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { AppButton, AppTextInput, FormScreen } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { AuthStackParamList } from '../../navigation/types';
import { authService } from '../../services/api';
import { useAuth } from '../../store/AuthContext';
import { ResendCode } from './ResendCode';

type Props = NativeStackScreenProps<AuthStackParamList, 'Otp'>;

export function OtpScreen({ route }: Props) {
  const { challenge, identifier } = route.params;
  const { signIn } = useAuth();
  const { submit, isSubmitting, errors } = useSubmit();
  const [code, setCode] = useState('');

  return (
    <FormScreen
      title="Enter the code"
      // The server never says whether an account exists, so neither can we.
      subtitle={
        challenge.purpose === 'login'
          ? `If ${identifier} is registered, we have sent it a 6-digit code.`
          : `We have sent a message to ${identifier}. Enter the 6-digit code from it.`
      }
      error={errors.message}>
      <AppTextInput
        label="6-digit code"
        value={code}
        onChangeText={text => setCode(text.replace(/\D/g, ''))}
        error={errors.fields.code}
        keyboardType="number-pad"
        autoComplete="sms-otp"
        maxLength={6}
        autoFocus
      />
      <AppButton
        label="Verify"
        disabled={code.length !== 6}
        loading={isSubmitting}
        onPress={() =>
          submit(async () => {
            await signIn(
              await authService.verifyOtp(challenge.challenge_id, code),
            );
          })
        }
      />
      <ResendCode challenge={challenge} />
    </FormScreen>
  );
}
