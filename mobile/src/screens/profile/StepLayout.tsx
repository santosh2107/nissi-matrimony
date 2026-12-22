import React, { PropsWithChildren, useCallback } from 'react';
import { StyleSheet, View } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import { AppButton, AppText, FormScreen, ProgressBar } from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { ProfileStackParamList } from '../../navigation/types';
import { FormErrors, Profile } from '../../services/api';
import { useProfile } from '../../store/ProfileContext';
import { colors, spacing } from '../../theme';
import { nextStep, stepIndex, StepRoute, WIZARD_STEPS } from './steps';

export type StepProps<R extends StepRoute> = NativeStackScreenProps<
  ProfileStackParamList,
  R
>;

/**
 * Saving a step goes to the next one during setup, or back when editing.
 */
/**
 * The message shown beside the save button. A field error sits next to its
 * field, which may be scrolled out of view, so point the member to it.
 */
export function formErrorOf(errors: FormErrors): string | undefined {
  if (errors.message) {
    return errors.message;
  }
  return Object.keys(errors.fields).length > 0
    ? 'Please correct the fields marked in red.'
    : undefined;
}

export function useStep<R extends StepRoute>({
  navigation,
  route,
}: StepProps<R>) {
  const { profile, setProfile } = useProfile();
  const { submit, isSubmitting, errors } = useSubmit();
  const params = route.params as { wizard?: boolean } | undefined;
  const wizard = params?.wizard ?? false;

  const proceed = useCallback(() => {
    const next = wizard ? nextStep(route.name) : null;
    if (next) {
      navigation.navigate(next, { wizard: true });
    } else {
      navigation.popToTop();
    }
  }, [navigation, route.name, wizard]);

  const save = useCallback(
    (request: () => Promise<Profile | void>) =>
      submit(async () => {
        const updated = await request();
        if (updated) {
          setProfile(updated);
        }
        proceed();
      }),
    [submit, setProfile, proceed],
  );

  return { profile, save, proceed, wizard, isSubmitting, errors };
}

interface StepLayoutProps extends PropsWithChildren {
  route: StepRoute;
  wizard: boolean;
  subtitle?: string;
  error?: string;
  onSave: () => void;
  onSkip?: () => void;
  saving: boolean;
  saveLabel?: string;
  /** Edits to an approved profile go back for review. */
  reviewWarning?: boolean;
}

export function StepLayout({
  route,
  wizard,
  subtitle,
  error,
  onSave,
  onSkip,
  saving,
  saveLabel,
  reviewWarning = false,
  children,
}: StepLayoutProps) {
  const index = stepIndex(route);
  const { profile } = useProfile();
  const isLast = index === WIZARD_STEPS.length - 1;

  return (
    <FormScreen
      title={WIZARD_STEPS[index].title}
      subtitle={subtitle}
      belowHeader
    >
      {wizard && (
        <View style={styles.progress}>
          <AppText variant="caption" color={colors.textSecondary}>
            {`Step ${index + 1} of ${WIZARD_STEPS.length}`}
          </AppText>
          <ProgressBar
            percent={((index + 1) / WIZARD_STEPS.length) * 100}
            label="Profile setup progress"
          />
        </View>
      )}
      {reviewWarning && profile.status === 'approved' && (
        <AppText variant="caption" color={colors.warning}>
          Saving changes sends your profile for review again. It is hidden from
          others until it is approved.
        </AppText>
      )}
      {children}
      {!!error && (
        <AppText color={colors.error} accessibilityLiveRegion="polite">
          {error}
        </AppText>
      )}
      <AppButton
        label={saveLabel ?? (wizard && !isLast ? 'Save and continue' : 'Save')}
        loading={saving}
        onPress={onSave}
      />
      {wizard && onSkip && (
        <AppButton
          label="Skip for now"
          variant="outline"
          disabled={saving}
          onPress={onSkip}
        />
      )}
    </FormScreen>
  );
}

const styles = StyleSheet.create({
  progress: {
    gap: spacing.xs,
  },
});
