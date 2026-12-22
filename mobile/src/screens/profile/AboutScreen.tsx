import React, { useState } from 'react';
import { StyleSheet } from 'react-native';
import { AppTextInput } from '../../components';
import { profileService } from '../../services/api';
import { textOrNull } from './options';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

const MAX_LENGTH = 1000;

export function AboutScreen(props: StepProps<'About'>) {
  const { profile, save, proceed, wizard, isSubmitting, errors } =
    useStep(props);
  const [about, setAbout] = useState(profile.about_me ?? '');

  return (
    <StepLayout
      route="About"
      wizard={wizard}
      subtitle="A few lines about personality, values and what matters. Do not include phone numbers or email addresses."
      error={formErrorOf(errors)}
      saving={isSubmitting}
      onSkip={proceed}
      reviewWarning
      onSave={() =>
        save(() => profileService.update({ about_me: textOrNull(about) }))
      }
    >
      <AppTextInput
        label="About me"
        value={about}
        onChangeText={setAbout}
        multiline
        maxLength={MAX_LENGTH}
        textAlignVertical="top"
        style={styles.text}
        helperText={`${about.length} / ${MAX_LENGTH}`}
        error={errors.fields.about_me}
      />
    </StepLayout>
  );
}

const styles = StyleSheet.create({
  text: {
    minHeight: 160,
  },
});
