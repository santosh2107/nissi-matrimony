import { useEffect, useMemo, useState, type PropsWithChildren } from 'react';
import { staffLogin, staffLogout, staffRefresh } from '../services/api';
import {
  StaffAuthContext,
  type StaffAuthState,
  type StaffAuthValue,
} from './useStaffAuth';

export function StaffAuthProvider({ children }: PropsWithChildren) {
  const [state, setState] = useState<StaffAuthState>({ status: 'restoring' });

  useEffect(() => {
    let isMounted = true;
    staffRefresh()
      .then(user => isMounted && setState({ status: 'signedIn', user }))
      .catch(() => isMounted && setState({ status: 'signedOut' }));
    return () => {
      isMounted = false;
    };
  }, []);

  const value = useMemo<StaffAuthValue>(
    () => ({
      state,
      signIn: async (email, password) => {
        const user = await staffLogin(email, password);
        setState({ status: 'signedIn', user });
      },
      signOut: async () => {
        await staffLogout();
        setState({ status: 'signedOut' });
      },
    }),
    [state],
  );
  return (
    <StaffAuthContext.Provider value={value}>
      {children}
    </StaffAuthContext.Provider>
  );
}
