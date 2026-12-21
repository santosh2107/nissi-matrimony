import React from 'react';
import { AppTextInput, Checkbox, ChoiceChips } from '../../components';
import { useRegistrationDetails } from './registrationDetails';

const CREATORS = [
  { value: 'self', label: 'Myself' },
  { value: 'parent', label: 'My child' },
  { value: 'sibling', label: 'My sibling' },
  { value: 'relative', label: 'My relative' },
  { value: 'guardian', label: 'My ward' },
] as const;

const GENDERS = [
  { value: 'female', label: 'Female' },
  { value: 'male', label: 'Male' },
] as const;

interface RegistrationDetailsFieldsProps {
  form: ReturnType<typeof useRegistrationDetails>;
  errors: Record<string, string>;
}

export function RegistrationDetailsFields({
  form,
  errors,
}: RegistrationDetailsFieldsProps) {
  const isForSelf = form.createdBy === null || form.createdBy === 'self';

  return (
    <>
      <ChoiceChips
        label="This profile is for"
        options={CREATORS}
        value={form.createdBy}
        onChange={form.setCreatedBy}
        error={errors.profile_created_by}
      />
      <ChoiceChips
        label={isForSelf ? 'Your gender' : 'Their gender'}
        options={GENDERS}
        value={form.gender}
        onChange={form.setGender}
        error={errors.gender}
      />
      <AppTextInput
        label={isForSelf ? 'Your date of birth' : 'Their date of birth'}
        placeholder="DD/MM/YYYY"
        value={form.dateOfBirth}
        onChangeText={form.setDateOfBirth}
        error={form.dateError ?? errors.date_of_birth}
        keyboardType="number-pad"
        maxLength={10}
      />
      <Checkbox
        label={
          isForSelf
            ? 'I accept the Terms of Use and Privacy Policy'
            : 'I accept the Terms of Use and Privacy Policy, and have their consent to create this profile'
        }
        checked={form.accepted}
        onChange={form.setAccepted}
      />
    </>
  );
}
