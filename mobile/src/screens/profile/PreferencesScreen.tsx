import React, { useState } from 'react';
import { StyleSheet } from 'react-native';
import { AppTextInput, MultiChoiceChips, SelectField } from '../../components';
import { Diet, Habit, MaritalStatus, profileService } from '../../services/api';
import { useProfile } from '../../store/ProfileContext';
import {
  AGES,
  DIETS,
  HABITS,
  HEIGHTS,
  listFromText,
  MARITAL_STATUSES,
  numberOrNull,
  textOrNull,
} from './options';
import { formErrorOf, StepLayout, StepProps, useStep } from './StepLayout';

function asText(value: number | null): string | null {
  return value === null ? null : String(value);
}

export function PreferencesScreen(props: StepProps<'Preferences'>) {
  const { profile, save, proceed, wizard, isSubmitting, errors } =
    useStep(props);
  const { setPreferences } = useProfile();
  const current = profile.preferences;
  const [ageMin, setAgeMin] = useState(asText(current.age_min));
  const [ageMax, setAgeMax] = useState(asText(current.age_max));
  const [heightMin, setHeightMin] = useState(asText(current.height_min_cm));
  const [heightMax, setHeightMax] = useState(asText(current.height_max_cm));
  const [marital, setMarital] = useState<MaritalStatus[]>(
    current.marital_statuses,
  );
  const [diets, setDiets] = useState<Diet[]>(current.diets);
  const [religions, setReligions] = useState(current.religions.join(', '));
  const [tongues, setTongues] = useState(current.mother_tongues.join(', '));
  const [locations, setLocations] = useState(current.locations.join(', '));
  const [educations, setEducations] = useState(current.educations.join(', '));
  const [occupations, setOccupations] = useState(
    current.occupations.join(', '),
  );
  const [smoking, setSmoking] = useState<Habit[]>(current.smoking);
  const [drinking, setDrinking] = useState<Habit[]>(current.drinking);
  const [about, setAbout] = useState(current.about_partner ?? '');

  return (
    <StepLayout
      route="Preferences"
      wizard={wizard}
      subtitle="Used to suggest matches. Leave anything open that does not matter to you."
      error={formErrorOf(errors)}
      saving={isSubmitting}
      onSkip={proceed}
      onSave={() =>
        save(async () => {
          setPreferences(
            await profileService.updatePreferences({
              age_min: numberOrNull(ageMin),
              age_max: numberOrNull(ageMax),
              height_min_cm: numberOrNull(heightMin),
              height_max_cm: numberOrNull(heightMax),
              marital_statuses: marital,
              diets,
              religions: listFromText(religions),
              mother_tongues: listFromText(tongues),
              locations: listFromText(locations),
              educations: listFromText(educations),
              occupations: listFromText(occupations),
              smoking,
              drinking,
              about_partner: textOrNull(about),
            }),
          );
        })
      }
    >
      <SelectField
        label="Age from"
        options={AGES}
        value={ageMin}
        onChange={setAgeMin}
        placeholder="Any"
        clearable
      />
      <SelectField
        label="Age to"
        error={errors.fields.age_max}
        options={AGES}
        value={ageMax}
        onChange={setAgeMax}
        placeholder="Any"
        clearable
      />
      <SelectField
        label="Height from"
        options={HEIGHTS}
        value={heightMin}
        onChange={setHeightMin}
        placeholder="Any"
        clearable
      />
      <SelectField
        label="Height to"
        error={errors.fields.height_max_cm}
        options={HEIGHTS}
        value={heightMax}
        onChange={setHeightMax}
        placeholder="Any"
        clearable
      />
      <MultiChoiceChips
        label="Marital status"
        options={MARITAL_STATUSES}
        value={marital}
        onChange={setMarital}
        helperText="None selected means any"
      />
      <MultiChoiceChips
        label="Diet"
        options={DIETS}
        value={diets}
        onChange={setDiets}
        helperText="None selected means any"
      />
      <AppTextInput
        label="Religions"
        helperText="Separate with commas. Empty means any"
        value={religions}
        onChangeText={setReligions}
      />
      <AppTextInput
        label="Mother tongues"
        helperText="Separate with commas. Empty means any"
        value={tongues}
        onChangeText={setTongues}
      />
      <AppTextInput
        label="Locations"
        placeholder="Cities, states or countries"
        helperText="Separate with commas. Empty means any"
        value={locations}
        onChangeText={setLocations}
      />
      <AppTextInput
        label="Qualifications"
        placeholder="e.g. MBA, nursing"
        helperText="Words to look for in a qualification. Empty means any"
        value={educations}
        onChangeText={setEducations}
      />
      <AppTextInput
        label="Occupations"
        placeholder="e.g. engineer, teacher"
        helperText="Words to look for in an occupation. Empty means any"
        value={occupations}
        onChangeText={setOccupations}
      />
      <MultiChoiceChips
        label="Smoking"
        options={HABITS}
        value={smoking}
        onChange={setSmoking}
        helperText="None selected means any"
      />
      <MultiChoiceChips
        label="Drinking"
        options={HABITS}
        value={drinking}
        onChange={setDrinking}
        helperText="None selected means any"
      />
      <AppTextInput
        label="About the partner you are looking for"
        value={about}
        onChangeText={setAbout}
        multiline
        maxLength={1000}
        textAlignVertical="top"
        style={styles.text}
      />
    </StepLayout>
  );
}

const styles = StyleSheet.create({
  text: {
    minHeight: 120,
  },
});
