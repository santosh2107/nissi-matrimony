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
  authService,
  AuthTokens,
  clearSession,
  refreshSession,
  setSessionEndedListener,
  startSession,
  User,
} from '../services/api';

type AuthState =
  | { status: 'restoring' }
  /** A session is stored, but the server could not be reached to confirm it. */
  | { status: 'unreachable' }
  | { status: 'signedOut' }
  | { status: 'signedIn'; user: User };

interface AuthContextValue {
  state: AuthState;
  restore: () => Promise<void>;
  signIn: (tokens: AuthTokens) => Promise<void>;
  signOut: (allDevices?: boolean) => Promise<void>;
  deleteAccount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: PropsWithChildren) {
  const [state, setState] = useState<AuthState>({ status: 'restoring' });

  const restore = useCallback(async () => {
    setState({ status: 'restoring' });
    try {
      const tokens = await refreshSession();
      setState(
        tokens
          ? { status: 'signedIn', user: tokens.user }
          : { status: 'signedOut' },
      );
    } catch {
      setState({ status: 'unreachable' });
    }
  }, []);

  useEffect(() => {
    setSessionEndedListener(() => setState({ status: 'signedOut' }));
    restore();
    return () => setSessionEndedListener(null);
  }, [restore]);

  const signIn = useCallback(async (tokens: AuthTokens) => {
    await startSession(tokens);
    setState({ status: 'signedIn', user: tokens.user });
  }, []);

  const signOut = useCallback(async (allDevices = false) => {
    try {
      await authService.logout(allDevices);
    } catch (error) {
      // Signing out of this device must work offline; for the other devices
      // the member needs to know it did not happen.
      if (allDevices) {
        throw error;
      }
    }
    await clearSession();
    setState({ status: 'signedOut' });
  }, []);

  const deleteAccount = useCallback(async () => {
    await authService.requestDeletion();
    await clearSession();
    setState({ status: 'signedOut' });
  }, []);

  const value = useMemo(
    () => ({ state, restore, signIn, signOut, deleteAccount }),
    [state, restore, signIn, signOut, deleteAccount],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return value;
}
