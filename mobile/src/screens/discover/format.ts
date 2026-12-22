import { ProfileCard, SearchFilters } from '../../services/api';
import {
  DIETS,
  heightLabel,
  INCOME_RANGES,
  labelOf,
  MARITAL_STATUSES,
} from '../profile/options';

/** The short facts under a result's name. */
export function cardDetails(card: ProfileCard): string {
  return [
    heightLabel(card.height_cm),
    labelOf(MARITAL_STATUSES, card.marital_status),
    card.religion,
  ]
    .filter(Boolean)
    .join(' · ');
}

/** A one-line description of a search, for saved and recent searches. */
export function describeFilters(filters: SearchFilters): string {
  const parts: string[] = [];
  if (filters.profile_id) {
    parts.push(`ID ${filters.profile_id}`);
  }
  if (filters.age_min || filters.age_max) {
    parts.push(`Age ${filters.age_min ?? 18}–${filters.age_max ?? 'any'}`);
  }
  if (filters.height_min_cm || filters.height_max_cm) {
    parts.push(
      `Height ${heightLabel(filters.height_min_cm ?? null) ?? 'any'}–${
        heightLabel(filters.height_max_cm ?? null) ?? 'any'
      }`,
    );
  }
  const place = [filters.city, filters.state, filters.country]
    .filter(Boolean)
    .join(', ');
  if (place) {
    parts.push(place);
  }
  for (const list of [filters.religions, filters.mother_tongues]) {
    if (list?.length) {
      parts.push(list.join(', '));
    }
  }
  if (filters.marital_statuses?.length) {
    parts.push(
      filters.marital_statuses
        .map(value => labelOf(MARITAL_STATUSES, value))
        .join(', '),
    );
  }
  if (filters.education) {
    parts.push(filters.education);
  }
  if (filters.occupation) {
    parts.push(filters.occupation);
  }
  if (filters.diets?.length) {
    parts.push(filters.diets.map(value => labelOf(DIETS, value)).join(', '));
  }
  if (filters.income_ranges?.length) {
    parts.push(
      filters.income_ranges
        .map(value => labelOf(INCOME_RANGES, value))
        .join(', '),
    );
  }
  if (filters.with_photo) {
    parts.push('With photo');
  }
  return parts.length ? parts.join(' · ') : 'All profiles';
}
