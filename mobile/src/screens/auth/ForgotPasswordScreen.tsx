import React, { useState } from 'react';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { AppButton, AppTextInput, FormScreen } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { AuthStackParamList } from '../../navigation/types';
import { authService } from '../../services/api';

type Props = NativeStackScreenProps<AuthStackParamList, 'ForgotPassword'>;

export function ForgotPasswordScreen({ navigation }: Props) {
  const { submit, isSubmitting, errors } = useSubmit();
  const [identifier, setIdentifier] = useState('');

  return (
    <FormScreen
      title="Reset password"
      subtitle="We will send a code to your registered mobile number or email."
      error={errors.message}>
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
      <AppButton
        label="Send code"
        disabled={!identifier.trim()}
        loading={isSubmitting}
        onPress={() =>
          submit(async () => {
            const challenge = await authService.forgotPassword(identifier);
            navigation.navigate('ResetPassword', {
              challenge,
              identifier: identifier.trim(),
            });
          })
        }
      />
    </FormScreen>
  );
}
