import React, {
  createContext,
  PropsWithChildren,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import {
  normalizeApiError,
  PartnerPreferences,
  PrivacySettings,
  Profile,
  profileService,
} from '../services/api';

type ProfileState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; profile: Profile };

interface ProfileContextValue {
  state: ProfileState;
  reload: () => Promise<void>;
  /** Replaces the profile with the one an API call returned. */
  setProfile: (profile: Profile) => void;
  setPreferences: (preferences: PartnerPreferences) => void;
  setPrivacy: (privacy: PrivacySettings) => void;
}

const ProfileContext = createContext<ProfileContextValue | null>(null);

/** The signed-in member's own profile, shared by every profile screen. */
export function ProfileProvider({ children }: PropsWithChildren) {
  const [state, setState] = useState<ProfileState>({ status: 'loading' });

  const reload = useCallback(async () => {
    setState({ status: 'loading' });
    try {
      setState({ status: 'ready', profile: await profileService.getMine() });
    } catch (error) {
      setState({ status: 'error', message: normalizeApiError(error).message });
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  const setProfile = useCallback(
    (profile: Profile) => setState({ status: 'ready', profile }),
    [],
  );

  const patch = useCallback(
    (changes: Partial<Profile>) =>
      setState(current =>
        current.status === 'ready'
          ? { status: 'ready', profile: { ...current.profile, ...changes } }
          : current,
      ),
    [],
  );

  const value = useMemo(
    () => ({
      state,
      reload,
      setProfile,
      setPreferences: (preferences: PartnerPreferences) =>
        patch({ preferences }),
      setPrivacy: (privacy: PrivacySettings) => patch({ privacy }),
    }),
    [state, reload, setProfile, patch],
  );
  return (
    <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>
  );
}

export function useProfileState(): ProfileContextValue {
  const value = useContext(ProfileContext);
  if (!value) {
    throw new Error('useProfileState must be used inside ProfileProvider');
  }
  return value;
}

/** For screens shown only once the profile has loaded. */
export function useProfile() {
  const value = useProfileState();
  if (value.state.status !== 'ready') {
    throw new Error('useProfile needs a loaded profile');
  }
  return { ...value, profile: value.state.profile };
}
