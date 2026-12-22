import React, { useState } from 'react';
import { AppTextInput } from '../../components';
import { profileService } from '../../services/api';
import { textOrNull } from './options';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

export function LocationScreen(props: StepProps<'Location'>) {
  const { profile, save, proceed, wizard, isSubmitting, errors } =
    useStep(props);
  const [country, setCountry] = useState(profile.country ?? 'India');
  const [state, setState] = useState(profile.state ?? '');
  const [city, setCity] = useState(profile.city ?? '');

  return (
    <StepLayout
      route="Location"
      wizard={wizard}
      subtitle="Where you live now."
      error={formErrorOf(errors)}
      saving={isSubmitting}
      onSkip={proceed}
      reviewWarning
      onSave={() =>
        save(() =>
          profileService.update({
            country: textOrNull(country),
            state: textOrNull(state),
            city: textOrNull(city),
          }),
        )
      }
    >
      <AppTextInput
        label="Country"
        value={country}
        onChangeText={setCountry}
        autoCapitalize="words"
        maxLength={60}
        error={errors.fields.country}
      />
      <AppTextInput
        label="State"
        value={state}
        onChangeText={setState}
        autoCapitalize="words"
        maxLength={60}
        error={errors.fields.state}
      />
      <AppTextInput
        label="City"
        value={city}
        onChangeText={setCity}
        autoCapitalize="words"
        maxLength={60}
        error={errors.fields.city}
      />
    </StepLayout>
  );
}
