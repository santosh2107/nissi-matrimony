import React, { useCallback, useEffect, useState } from 'react';
import {
  AppButton,
  AppText,
  ErrorState,
  FormScreen,
  LoadingState,
  MultiChoiceChips,
} from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { matchService, MustHave, normalizeApiError } from '../../services/api';
import { colors } from '../../theme';

export const MUST_HAVES: readonly { value: MustHave; label: string }[] = [
  { value: 'age', label: 'Age' },
  { value: 'height', label: 'Height' },
  { value: 'marital_status', label: 'Marital status' },
  { value: 'religion', label: 'Religion' },
  { value: 'mother_tongue', label: 'Mother tongue' },
  { value: 'location', label: 'Location' },
  { value: 'diet', label: 'Diet' },
];

type Loaded =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready' };

/** Which partner preferences leave out profiles that do not meet them. */
export function MatchSettingsScreen() {
  const [loaded, setLoaded] = useState<Loaded>({ status: 'loading' });
  const [mustHave, setMustHave] = useState<MustHave[]>([]);
  const [saved, setSaved] = useState(false);
  const { submit, isSubmitting, errors } = useSubmit();

  const load = useCallback(async () => {
    setLoaded({ status: 'loading' });
    try {
      setMustHave(await matchService.mustHaves());
      setLoaded({ status: 'ready' });
    } catch (error) {
      setLoaded({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loaded.status === 'loading') {
    return <LoadingState message="Loading your settings…" />;
  }
  if (loaded.status === 'error') {
    return (
      <ErrorState
        title="Could not load your settings"
        message={loaded.message}
        onRetry={load}
      />
    );
  }

  const save = () =>
    submit(async () => {
      setSaved(false);
      setMustHave(await matchService.setMustHaves(mustHave));
      setSaved(true);
    });

  return (
    <FormScreen
      title="Must-haves"
      subtitle="Profiles that do not meet these preferences are left out of your matches. Your other preferences only change the order."
      error={errors.message ?? errors.fields.must_have}
      belowHeader
    >
      <MultiChoiceChips
        label="Treat as must-haves"
        options={MUST_HAVES}
        value={mustHave}
        onChange={value => {
          setSaved(false);
          setMustHave(value);
        }}
        helperText="A must-have applies only when you have set that preference in your partner preferences."
      />
      <AppButton
        label="Save"
        onPress={save}
        loading={isSubmitting}
        disabled={isSubmitting}
      />
      {saved && (
        <AppText color={colors.success} accessibilityLiveRegion="polite">
          Saved. Your matches will be updated.
        </AppText>
      )}
    </FormScreen>
  );
}
