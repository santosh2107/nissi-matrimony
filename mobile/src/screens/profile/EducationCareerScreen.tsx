import React, { useState } from 'react';
import { AppTextInput, SelectField } from '../../components';
import { IncomeRange, profileService } from '../../services/api';
import { INCOME_RANGES, textOrNull } from './options';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

export function EducationCareerScreen(props: StepProps<'EducationCareer'>) {
  const { profile, save, proceed, wizard, isSubmitting, errors } =
    useStep(props);
  const [degree, setDegree] = useState(profile.education.degree ?? '');
  const [institution, setInstitution] = useState(
    profile.education.institution ?? '',
  );
  const [occupation, setOccupation] = useState(
    profile.profession.occupation ?? '',
  );
  const [company, setCompany] = useState(profile.profession.company ?? '');
  const [income, setIncome] = useState<IncomeRange | null>(
    profile.profession.income_range,
  );

  return (
    <StepLayout
      route="EducationCareer"
      wizard={wizard}
      error={formErrorOf(errors)}
      saving={isSubmitting}
      onSkip={proceed}
      reviewWarning
      onSave={() =>
        save(() =>
          profileService.update({
            education: {
              degree: textOrNull(degree),
              institution: textOrNull(institution),
            },
            profession: {
              occupation: textOrNull(occupation),
              company: textOrNull(company),
              income_range: income,
            },
          }),
        )
      }
    >
      <AppTextInput
        label="Highest qualification"
        placeholder="e.g. B.Tech Computer Science"
        value={degree}
        onChangeText={setDegree}
        maxLength={100}
        error={errors.fields.degree}
      />
      <AppTextInput
        label="College or university (optional)"
        value={institution}
        onChangeText={setInstitution}
        maxLength={120}
        error={errors.fields.institution}
      />
      <AppTextInput
        label="Occupation"
        placeholder="e.g. Software engineer"
        value={occupation}
        onChangeText={setOccupation}
        maxLength={100}
        error={errors.fields.occupation}
      />
      <AppTextInput
        label="Company (optional)"
        value={company}
        onChangeText={setCompany}
        maxLength={120}
        error={errors.fields.company}
      />
      <SelectField
        label="Annual income (optional)"
        options={INCOME_RANGES}
        value={income}
        onChange={setIncome}
        clearable
        error={errors.fields.income_range}
      />
    </StepLayout>
  );
}
