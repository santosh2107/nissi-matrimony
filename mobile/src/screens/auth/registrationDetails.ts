import { useState } from 'react';
import {
  Gender,
  ProfileCreator,
  RegistrationDetails,
} from '../../services/api';

/** Inserts the slashes while a date is typed as DD/MM/YYYY. */
export function formatDateInput(text: string): string {
  const digits = text.replace(/\D/g, '').slice(0, 8);
  return [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4)]
    .filter(Boolean)
    .join('/');
}

/** Converts DD/MM/YYYY to YYYY-MM-DD; null when it is not a real date. */
export function toIsoDate(text: string): string | null {
  const match = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text);
  if (!match) {
    return null;
  }
  const [, day, month, year] = match;
  const iso = `${year}-${month}-${day}`;
  const parsed = new Date(`${iso}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) &&
    parsed.toISOString().startsWith(iso)
    ? iso
    : null;
}

/** State behind RegistrationDetailsFields, shared by both ways to register. */
export function useRegistrationDetails() {
  const [dateOfBirth, setDateOfBirth] = useState('');
  const [gender, setGender] = useState<Gender | null>(null);
  const [createdBy, setCreatedBy] = useState<ProfileCreator | null>(null);
  const [accepted, setAccepted] = useState(false);

  const isoDate = toIsoDate(dateOfBirth);
  const details: RegistrationDetails | null =
    isoDate && gender && createdBy && accepted
      ? {
          date_of_birth: isoDate,
          gender,
          profile_created_by: createdBy,
          accept_terms: true,
          accept_privacy: true,
        }
      : null;

  return {
    dateOfBirth,
    setDateOfBirth: (text: string) => setDateOfBirth(formatDateInput(text)),
    dateError:
      dateOfBirth.length === 10 && !isoDate ? 'Enter a valid date' : undefined,
    gender,
    setGender,
    createdBy,
    setCreatedBy,
    accepted,
    setAccepted,
    /** Null until every field is filled in. */
    details,
  };
}
