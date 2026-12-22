import {
  Audience,
  Diet,
  FamilyType,
  FamilyValues,
  Habit,
  IncomeRange,
  MaritalStatus,
} from '../../services/api';

type Options<T extends string> = readonly { value: T; label: string }[];

export const MARITAL_STATUSES: Options<MaritalStatus> = [
  { value: 'never_married', label: 'Never married' },
  { value: 'divorced', label: 'Divorced' },
  { value: 'widowed', label: 'Widowed' },
  { value: 'awaiting_divorce', label: 'Awaiting divorce' },
];

export const INCOME_RANGES: Options<IncomeRange> = [
  { value: 'below_3_lakh', label: 'Below ₹3 lakh' },
  { value: '3_to_5_lakh', label: '₹3–5 lakh' },
  { value: '5_to_10_lakh', label: '₹5–10 lakh' },
  { value: '10_to_20_lakh', label: '₹10–20 lakh' },
  { value: '20_to_35_lakh', label: '₹20–35 lakh' },
  { value: '35_to_50_lakh', label: '₹35–50 lakh' },
  { value: 'above_50_lakh', label: 'Above ₹50 lakh' },
];

export const FAMILY_TYPES: Options<FamilyType> = [
  { value: 'nuclear', label: 'Nuclear' },
  { value: 'joint', label: 'Joint' },
];

export const FAMILY_VALUES: Options<FamilyValues> = [
  { value: 'traditional', label: 'Traditional' },
  { value: 'moderate', label: 'Moderate' },
  { value: 'liberal', label: 'Liberal' },
];

export const DIETS: Options<Diet> = [
  { value: 'vegetarian', label: 'Vegetarian' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'non_vegetarian', label: 'Non-vegetarian' },
  { value: 'vegan', label: 'Vegan' },
];

export const HABITS: Options<Habit> = [
  { value: 'no', label: 'No' },
  { value: 'occasionally', label: 'Occasionally' },
  { value: 'yes', label: 'Yes' },
];

export const PHOTO_AUDIENCES: Options<Audience> = [
  { value: 'all_members', label: 'All members' },
  { value: 'connections', label: 'Connections only' },
];

export const CONTACT_AUDIENCES: Options<Audience> = [
  { value: 'connections', label: 'Connections only' },
  { value: 'nobody', label: 'Nobody' },
];

export const INCOME_AUDIENCES: Options<Audience> = [
  { value: 'all_members', label: 'All members' },
  { value: 'connections', label: 'Connections only' },
  { value: 'nobody', label: 'Nobody' },
];

const INCH_CM = 2.54;

/** Heights from 4'0" to 7'0", stored in centimetres. */
export const HEIGHTS: Options<string> = Array.from({ length: 37 }, (_, i) => {
  const inches = 48 + i;
  const cm = Math.round(inches * INCH_CM);
  return {
    value: String(cm),
    label: `${Math.floor(inches / 12)}' ${inches % 12}" (${cm} cm)`,
  };
});

export const AGES: Options<string> = Array.from({ length: 63 }, (_, i) => ({
  value: String(18 + i),
  label: `${18 + i} years`,
}));

export function labelOf<T extends string>(
  options: Options<T>,
  value: T | null | undefined,
): string | null {
  return options.find(option => option.value === value)?.label ?? null;
}

export function heightLabel(cm: number | null): string | null {
  if (cm === null) {
    return null;
  }
  const inches = Math.round(cm / INCH_CM);
  return `${Math.floor(inches / 12)}' ${inches % 12}" (${cm} cm)`;
}

/** Empty text means "not given". */
export function textOrNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

export function numberOrNull(value: string | null): number | null {
  return value === null || value === '' ? null : Number(value);
}

export function listFromText(value: string): string[] {
  return value
    .split(',')
    .map(item => item.trim())
    .filter(Boolean);
}

/** Names used in `missing_for_submission`, as the member sees them. */
export const FIELD_LABELS: Record<string, string> = {
  full_name: 'Full name',
  marital_status: 'Marital status',
  height_cm: 'Height',
  mother_tongue: 'Mother tongue',
  country: 'Country',
  state: 'State',
  city: 'City',
  'education.degree': 'Highest qualification',
  'profession.occupation': 'Occupation',
  about_me: 'About me',
};
