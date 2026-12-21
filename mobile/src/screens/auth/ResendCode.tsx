import React, { useEffect, useState } from 'react';
import { AppButton, AppText } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { authService, OtpChallenge } from '../../services/api';
import { colors } from '../../theme';

interface ResendCodeProps {
  challenge: OtpChallenge;
}

/** Asks for a new code once the server's cooldown is over. */
export function ResendCode({ challenge }: ResendCodeProps) {
  const { submit, isSubmitting, errors } = useSubmit();
  const [secondsLeft, setSecondsLeft] = useState(challenge.resend_in);

  useEffect(() => {
    if (secondsLeft <= 0) {
      return;
    }
    const timer = setTimeout(() => setSecondsLeft(secondsLeft - 1), 1000);
    return () => clearTimeout(timer);
  }, [secondsLeft]);

  return (
    <>
      <AppButton
        label={
          secondsLeft > 0 ? `Resend code in ${secondsLeft}s` : 'Resend code'
        }
        variant="outline"
        disabled={secondsLeft > 0}
        loading={isSubmitting}
        onPress={() =>
          submit(async () => {
            const renewed = await authService.resendOtp(challenge.challenge_id);
            setSecondsLeft(renewed.resend_in);
          })
        }
      />
      {!!errors.message && (
        <AppText color={colors.error}>{errors.message}</AppText>
      )}
    </>
  );
}
