import React, { useState } from 'react';
import { AppTextInput, ChoiceChips, SelectField } from '../../components';
import { MaritalStatus, profileService } from '../../services/api';
import { HEIGHTS, MARITAL_STATUSES, numberOrNull, textOrNull } from './options';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

export function BasicDetailsScreen(props: StepProps<'BasicDetails'>) {
  const { profile, save, proceed, wizard, isSubmitting, errors } =
    useStep(props);
  const [fullName, setFullName] = useState(profile.full_name ?? '');
  const [maritalStatus, setMaritalStatus] = useState<MaritalStatus | null>(
    profile.marital_status,
  );
  const [height, setHeight] = useState<string | null>(
    profile.height_cm === null ? null : String(profile.height_cm),
  );
  const [motherTongue, setMotherTongue] = useState(profile.mother_tongue ?? '');
  const [religion, setReligion] = useState(profile.religion ?? '');
  const [community, setCommunity] = useState(profile.community ?? '');
  const isForSelf = profile.profile_created_by === 'self';

  return (
    <StepLayout
      route="BasicDetails"
      wizard={wizard}
      subtitle={
        isForSelf
          ? undefined
          : 'Enter the details of the person this profile is for.'
      }
      error={formErrorOf(errors)}
      saving={isSubmitting}
      onSkip={proceed}
      reviewWarning
      onSave={() =>
        save(() =>
          profileService.update({
            full_name: textOrNull(fullName),
            marital_status: maritalStatus,
            height_cm: numberOrNull(height),
            mother_tongue: textOrNull(motherTongue),
            religion: textOrNull(religion),
            community: textOrNull(community),
          }),
        )
      }
    >
      <AppTextInput
        label="Full name"
        value={fullName}
        onChangeText={setFullName}
        autoCapitalize="words"
        autoComplete={isForSelf ? 'name' : 'off'}
        maxLength={80}
        error={errors.fields.full_name}
      />
      <ChoiceChips
        label="Marital status"
        options={MARITAL_STATUSES}
        value={maritalStatus}
        onChange={setMaritalStatus}
        error={errors.fields.marital_status}
      />
      <SelectField
        label="Height"
        options={HEIGHTS}
        value={height}
        onChange={setHeight}
        error={errors.fields.height_cm}
      />
      <AppTextInput
        label="Mother tongue"
        value={motherTongue}
        onChangeText={setMotherTongue}
        autoCapitalize="words"
        maxLength={60}
        error={errors.fields.mother_tongue}
      />
      <AppTextInput
        label="Religion (optional)"
        value={religion}
        onChangeText={setReligion}
        autoCapitalize="words"
        maxLength={60}
        error={errors.fields.religion}
      />
      <AppTextInput
        label="Community or denomination (optional)"
        value={community}
        onChangeText={setCommunity}
        autoCapitalize="words"
        maxLength={60}
        error={errors.fields.community}
      />
    </StepLayout>
  );
}
