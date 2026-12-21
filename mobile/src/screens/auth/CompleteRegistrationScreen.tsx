import React from 'react';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { AppButton, FormScreen } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { AuthStackParamList } from '../../navigation/types';
import { authService } from '../../services/api';
import { useAuth } from '../../store/AuthContext';
import { useRegistrationDetails } from './registrationDetails';
import { RegistrationDetailsFields } from './RegistrationDetailsFields';

type Props = NativeStackScreenProps<AuthStackParamList, 'CompleteRegistration'>;

/** Collects what Google does not provide when a new member signs in with it. */
export function CompleteRegistrationScreen({ route }: Props) {
  const { signIn } = useAuth();
  const { submit, isSubmitting, errors } = useSubmit();
  const form = useRegistrationDetails();

  return (
    <FormScreen
      title="A few more details"
      subtitle="We need these to create your account."
      error={errors.message}>
      <RegistrationDetailsFields form={form} errors={errors.fields} />
      <AppButton
        label="Create account"
        disabled={!form.details}
        loading={isSubmitting}
        onPress={() =>
          submit(async () => {
            await signIn(
              await authService.google(
                route.params.googleIdToken,
                form.details!,
              ),
            );
          })
        }
      />
    </FormScreen>
  );
}
