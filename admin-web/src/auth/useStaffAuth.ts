import { createContext, useContext } from 'react';
import type { StaffUser } from '../services/api';

export type StaffAuthState =
  | { status: 'restoring' }
  | { status: 'signedOut' }
  | { status: 'signedIn'; user: StaffUser };

export interface StaffAuthValue {
  state: StaffAuthState;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

export const StaffAuthContext = createContext<StaffAuthValue | null>(null);

export function useStaffAuth(): StaffAuthValue {
  const value = useContext(StaffAuthContext);
  if (!value) {
    throw new Error('useStaffAuth must be used inside StaffAuthProvider');
  }
  return value;
}
