import React, { useState } from 'react';
import { AppTextInput, ChoiceChips } from '../../components';
import { Diet, Habit, profileService } from '../../services/api';
import { DIETS, HABITS, listFromText } from './options';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

export function LifestyleScreen(props: StepProps<'Lifestyle'>) {
  const { profile, save, proceed, wizard, isSubmitting, errors } =
    useStep(props);
  const { lifestyle } = profile;
  const [diet, setDiet] = useState<Diet | null>(lifestyle.diet);
  const [smoking, setSmoking] = useState<Habit | null>(lifestyle.smoking);
  const [drinking, setDrinking] = useState<Habit | null>(lifestyle.drinking);
  const [hobbies, setHobbies] = useState(lifestyle.hobbies.join(', '));

  return (
    <StepLayout
      route="Lifestyle"
      wizard={wizard}
      error={formErrorOf(errors)}
      saving={isSubmitting}
      onSkip={proceed}
      reviewWarning
      onSave={() =>
        save(() =>
          profileService.update({
            lifestyle: {
              diet,
              smoking,
              drinking,
              hobbies: listFromText(hobbies),
            },
          }),
        )
      }
    >
      <ChoiceChips
        label="Diet"
        options={DIETS}
        value={diet}
        onChange={setDiet}
      />
      <ChoiceChips
        label="Smoking"
        options={HABITS}
        value={smoking}
        onChange={setSmoking}
      />
      <ChoiceChips
        label="Drinking"
        options={HABITS}
        value={drinking}
        onChange={setDrinking}
      />
      <AppTextInput
        label="Hobbies and interests"
        placeholder="e.g. Music, Reading, Cricket"
        helperText="Separate them with commas"
        value={hobbies}
        onChangeText={setHobbies}
        error={errors.fields.hobbies ?? errors.fields['0']}
      />
    </StepLayout>
  );
}
