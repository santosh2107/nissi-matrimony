import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  AppTextInput,
  Checkbox,
  ChoiceChips,
  FormScreen,
  MultiChoiceChips,
  SelectField,
} from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { DiscoverStackParamList } from '../../navigation/types';
import {
  discoveryService,
  Diet,
  Habit,
  IncomeRange,
  MaritalStatus,
  SearchFilters,
  SortOrder,
} from '../../services/api';
import { useDiscover } from '../../store/DiscoverContext';
import { colors, spacing } from '../../theme';
import {
  AGES,
  DIETS,
  HABITS,
  HEIGHTS,
  INCOME_RANGES,
  listFromText,
  MARITAL_STATUSES,
  numberOrNull,
  textOrNull,
} from '../profile/options';

type Props = NativeStackScreenProps<DiscoverStackParamList, 'Filters'>;

const SORTS = [
  { value: 'newest', label: 'Newest' },
  { value: 'recently_active', label: 'Recently active' },
  { value: 'age_ascending', label: 'Youngest' },
  { value: 'age_descending', label: 'Oldest' },
] as const;

const asText = (value: number | null | undefined) =>
  value === null || value === undefined ? null : String(value);

export function FiltersScreen({ navigation }: Props) {
  const { filters, sort, setSearch } = useDiscover();
  const { submit, isSubmitting, errors } = useSubmit();
  const [ageMin, setAgeMin] = useState(asText(filters.age_min));
  const [ageMax, setAgeMax] = useState(asText(filters.age_max));
  const [heightMin, setHeightMin] = useState(asText(filters.height_min_cm));
  const [heightMax, setHeightMax] = useState(asText(filters.height_max_cm));
  const [marital, setMarital] = useState<MaritalStatus[]>(
    filters.marital_statuses ?? [],
  );
  const [religions, setReligions] = useState(
    (filters.religions ?? []).join(', '),
  );
  const [tongues, setTongues] = useState(
    (filters.mother_tongues ?? []).join(', '),
  );
  const [country, setCountry] = useState(filters.country ?? '');
  const [state, setState] = useState(filters.state ?? '');
  const [city, setCity] = useState(filters.city ?? '');
  const [education, setEducation] = useState(filters.education ?? '');
  const [occupation, setOccupation] = useState(filters.occupation ?? '');
  const [diets, setDiets] = useState<Diet[]>(filters.diets ?? []);
  const [smoking, setSmoking] = useState<Habit[]>(filters.smoking ?? []);
  const [drinking, setDrinking] = useState<Habit[]>(filters.drinking ?? []);
  const [incomes, setIncomes] = useState<IncomeRange[]>(
    filters.income_ranges ?? [],
  );
  const [withPhoto, setWithPhoto] = useState(!!filters.with_photo);
  const [order, setOrder] = useState<SortOrder>(sort);
  const [searchName, setSearchName] = useState('');
  const [savedAs, setSavedAs] = useState<string | null>(null);

  const ageMinNumber = numberOrNull(ageMin);
  const ageMaxNumber = numberOrNull(ageMax);
  const heightMinNumber = numberOrNull(heightMin);
  const heightMaxNumber = numberOrNull(heightMax);
  const ageError =
    ageMinNumber !== null &&
    ageMaxNumber !== null &&
    ageMinNumber > ageMaxNumber
      ? 'The highest age cannot be below the lowest age'
      : undefined;
  const heightError =
    heightMinNumber !== null &&
    heightMaxNumber !== null &&
    heightMinNumber > heightMaxNumber
      ? 'The highest height cannot be below the lowest height'
      : undefined;

  const current = (): SearchFilters => ({
    age_min: ageMinNumber,
    age_max: ageMaxNumber,
    height_min_cm: heightMinNumber,
    height_max_cm: heightMaxNumber,
    marital_statuses: marital,
    religions: listFromText(religions),
    mother_tongues: listFromText(tongues),
    country: textOrNull(country),
    state: textOrNull(state),
    city: textOrNull(city),
    education: textOrNull(education),
    occupation: textOrNull(occupation),
    diets,
    smoking,
    drinking,
    income_ranges: incomes,
    with_photo: withPhoto,
  });

  const showResults = () => {
    setSearch(current(), order);
    navigation.goBack();
  };

  const clearAll = () => {
    setSearch({}, 'newest');
    navigation.goBack();
  };

  const saveSearch = () =>
    submit(async () => {
      const name = searchName.trim();
      const saved = await discoveryService.saveSearch(name, current());
      setSavedAs(saved.name);
      setSearchName('');
    });

  const invalid = !!ageError || !!heightError;

  return (
    <FormScreen
      title="Filters"
      subtitle="Leave anything open that does not matter to you."
      belowHeader
    >
      <ChoiceChips
        label="Sort by"
        options={SORTS}
        value={order}
        onChange={setOrder}
      />
      <View style={styles.pair}>
        <View style={styles.half}>
          <SelectField
            label="Age from"
            options={AGES}
            value={ageMin}
            onChange={setAgeMin}
            placeholder="Any"
            clearable
          />
        </View>
        <View style={styles.half}>
          <SelectField
            label="Age to"
            options={AGES}
            value={ageMax}
            onChange={setAgeMax}
            placeholder="Any"
            clearable
            error={ageError}
          />
        </View>
      </View>
      <View style={styles.pair}>
        <View style={styles.half}>
          <SelectField
            label="Height from"
            options={HEIGHTS}
            value={heightMin}
            onChange={setHeightMin}
            placeholder="Any"
            clearable
          />
        </View>
        <View style={styles.half}>
          <SelectField
            label="Height to"
            options={HEIGHTS}
            value={heightMax}
            onChange={setHeightMax}
            placeholder="Any"
            clearable
            error={heightError}
          />
        </View>
      </View>
      <MultiChoiceChips
        label="Marital status"
        options={MARITAL_STATUSES}
        value={marital}
        onChange={setMarital}
      />
      <AppTextInput
        label="Religion or denomination"
        helperText="Separate with commas"
        value={religions}
        onChangeText={setReligions}
      />
      <AppTextInput
        label="Mother tongue"
        helperText="Separate with commas"
        value={tongues}
        onChangeText={setTongues}
      />
      <AppTextInput label="Country" value={country} onChangeText={setCountry} />
      <AppTextInput label="State" value={state} onChangeText={setState} />
      <AppTextInput label="City" value={city} onChangeText={setCity} />
      <AppTextInput
        label="Qualification contains"
        placeholder="e.g. B.Tech"
        value={education}
        onChangeText={setEducation}
      />
      <AppTextInput
        label="Occupation contains"
        placeholder="e.g. Engineer"
        value={occupation}
        onChangeText={setOccupation}
      />
      <MultiChoiceChips
        label="Diet"
        options={DIETS}
        value={diets}
        onChange={setDiets}
      />
      <MultiChoiceChips
        label="Smoking"
        options={HABITS}
        value={smoking}
        onChange={setSmoking}
      />
      <MultiChoiceChips
        label="Drinking"
        options={HABITS}
        value={drinking}
        onChange={setDrinking}
      />
      <MultiChoiceChips
        label="Annual income"
        helperText="Only members who show their income to everyone are matched"
        options={INCOME_RANGES}
        value={incomes}
        onChange={setIncomes}
      />
      <Checkbox
        label="Only profiles with a photo"
        checked={withPhoto}
        onChange={setWithPhoto}
      />
      <AppButton
        label="Show results"
        disabled={invalid}
        onPress={showResults}
      />
      <AppButton
        label="Clear all filters"
        variant="outline"
        onPress={clearAll}
      />
      <View style={styles.save}>
        <AppTextInput
          label="Save these filters as"
          placeholder="e.g. Kerala, 25 to 30"
          value={searchName}
          onChangeText={setSearchName}
          error={errors.fields.name}
          maxLength={60}
        />
        {!!errors.message && (
          <AppText color={colors.error} accessibilityLiveRegion="polite">
            {errors.message}
          </AppText>
        )}
        {!!savedAs && (
          <AppText color={colors.success} accessibilityLiveRegion="polite">
            Saved as "{savedAs}".
          </AppText>
        )}
        <AppButton
          label="Save search"
          variant="secondary"
          loading={isSubmitting}
          disabled={invalid || !searchName.trim()}
          onPress={saveSearch}
        />
      </View>
    </FormScreen>
  );
}

const styles = StyleSheet.create({
  pair: {
    flexDirection: 'row',
    gap: spacing.sm,
  },
  half: {
    flex: 1,
  },
  save: {
    gap: spacing.sm,
    marginTop: spacing.md,
  },
});
