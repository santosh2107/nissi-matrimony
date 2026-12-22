import React, { useState } from 'react';
import { AppTextInput, ChoiceChips } from '../../components';
import { FamilyType, FamilyValues, profileService } from '../../services/api';
import { FAMILY_TYPES, FAMILY_VALUES, textOrNull } from './options';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

function countOrNull(value: string): number | null {
  return /^\d{1,2}$/.test(value.trim()) ? Number(value.trim()) : null;
}

export function FamilyScreen(props: StepProps<'Family'>) {
  const { profile, save, proceed, wizard, isSubmitting, errors } =
    useStep(props);
  const { family } = profile;
  const [father, setFather] = useState(family.father_occupation ?? '');
  const [mother, setMother] = useState(family.mother_occupation ?? '');
  const [brothers, setBrothers] = useState(family.brothers?.toString() ?? '');
  const [sisters, setSisters] = useState(family.sisters?.toString() ?? '');
  const [type, setType] = useState<FamilyType | null>(family.family_type);
  const [values, setValues] = useState<FamilyValues | null>(
    family.family_values,
  );

  return (
    <StepLayout
      route="Family"
      wizard={wizard}
      error={formErrorOf(errors)}
      saving={isSubmitting}
      onSkip={proceed}
      reviewWarning
      onSave={() =>
        save(() =>
          profileService.update({
            family: {
              father_occupation: textOrNull(father),
              mother_occupation: textOrNull(mother),
              brothers: countOrNull(brothers),
              sisters: countOrNull(sisters),
              family_type: type,
              family_values: values,
            },
          }),
        )
      }
    >
      <AppTextInput
        label="Father's occupation"
        value={father}
        onChangeText={setFather}
        maxLength={100}
        error={errors.fields.father_occupation}
      />
      <AppTextInput
        label="Mother's occupation"
        value={mother}
        onChangeText={setMother}
        maxLength={100}
        error={errors.fields.mother_occupation}
      />
      <AppTextInput
        label="Number of brothers"
        value={brothers}
        onChangeText={setBrothers}
        keyboardType="number-pad"
        maxLength={2}
        error={errors.fields.brothers}
      />
      <AppTextInput
        label="Number of sisters"
        value={sisters}
        onChangeText={setSisters}
        keyboardType="number-pad"
        maxLength={2}
        error={errors.fields.sisters}
      />
      <ChoiceChips
        label="Family type"
        options={FAMILY_TYPES}
        value={type}
        onChange={setType}
      />
      <ChoiceChips
        label="Family values"
        options={FAMILY_VALUES}
        value={values}
        onChange={setValues}
      />
    </StepLayout>
  );
}
