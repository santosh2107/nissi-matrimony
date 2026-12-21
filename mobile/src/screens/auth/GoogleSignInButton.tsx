import React from 'react';
import { AppButton, AppText } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { authService, normalizeApiError } from '../../services/api';
import { getGoogleIdToken, isGoogleConfigured } from '../../services/googleAuth';
import { useAuth } from '../../store/AuthContext';
import { colors } from '../../theme';

interface GoogleSignInButtonProps {
  onRegistrationRequired: (idToken: string) => void;
}

/** Hidden until GOOGLE_WEB_CLIENT_ID is set in mobile/.env. */
export function GoogleSignInButton({
  onRegistrationRequired,
}: GoogleSignInButtonProps) {
  const { signIn } = useAuth();
  const { submit, isSubmitting, errors } = useSubmit();

  if (!isGoogleConfigured) {
    return null;
  }

  const handlePress = () =>
    submit(async () => {
      const idToken = await getGoogleIdToken();
      if (!idToken) {
        return;
      }
      try {
        await signIn(await authService.google(idToken));
      } catch (error) {
        if (normalizeApiError(error).code !== 'REGISTRATION_REQUIRED') {
          throw error;
        }
        onRegistrationRequired(idToken);
      }
    });

  return (
    <>
      <AppButton
        label="Continue with Google"
        variant="outline"
        loading={isSubmitting}
        onPress={handlePress}
      />
      {!!errors.message && (
        <AppText color={colors.error}>{errors.message}</AppText>
      )}
    </>
  );
}
