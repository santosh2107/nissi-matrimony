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
import { useRegistrationDetails } from './registrationDetails';
import { RegistrationDetailsFields } from './RegistrationDetailsFields';

type Props = NativeStackScreenProps<AuthStackParamList, 'Register'>;

const CONTACTS = [
  { value: 'phone', label: 'Mobile number' },
  { value: 'email', label: 'Email' },
] as const;

export function RegisterScreen({ navigation }: Props) {
  const { submit, isSubmitting, errors } = useSubmit();
  const form = useRegistrationDetails();
  const [contact, setContact] = useState<'phone' | 'email'>('phone');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');

  const isEmail = contact === 'email';
  const isComplete =
    !!form.details && !!identifier.trim() && (!isEmail || password.length > 0);

  const handleSubmit = () =>
    submit(async () => {
      const challenge = await authService.register({
        ...form.details!,
        identifier,
        password: isEmail ? password : undefined,
      });
      navigation.navigate('Otp', { challenge, identifier: identifier.trim() });
    });

  return (
    <FormScreen title="Create account" error={errors.message}>
      <ChoiceChips
        label="Register with"
        options={CONTACTS}
        value={contact}
        onChange={value => {
          setContact(value);
          setIdentifier('');
        }}
      />
      <AppTextInput
        key={contact}
        label={isEmail ? 'Email' : 'Mobile number'}
        value={identifier}
        onChangeText={setIdentifier}
        error={errors.fields.identifier}
        autoCapitalize="none"
        autoCorrect={false}
        autoComplete={isEmail ? 'email' : 'tel'}
        keyboardType={isEmail ? 'email-address' : 'phone-pad'}
      />
      {isEmail && (
        <AppTextInput
          label="Password"
          helperText="At least 8 characters, with a letter and a number"
          value={password}
          onChangeText={setPassword}
          error={errors.fields.password}
          secureTextEntry
          autoCapitalize="none"
          autoComplete="new-password"
        />
      )}
      <RegistrationDetailsFields form={form} errors={errors.fields} />
      <AppButton
        label="Continue"
        disabled={!isComplete}
        loading={isSubmitting}
        onPress={handleSubmit}
      />
    </FormScreen>
  );
}
