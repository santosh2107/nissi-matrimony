import { GOOGLE_WEB_CLIENT_ID } from '@env';
import { GoogleSignin } from '@react-native-google-signin/google-signin';

export const isGoogleConfigured = !!GOOGLE_WEB_CLIENT_ID;

if (isGoogleConfigured) {
  GoogleSignin.configure({ webClientId: GOOGLE_WEB_CLIENT_ID });
}

/** Opens Google's account picker. Resolves to null when the member cancels. */
export async function getGoogleIdToken(): Promise<string | null> {
  await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
  // Forget the last choice, so the picker always offers every account.
  await GoogleSignin.signOut();
  const result = await GoogleSignin.signIn();
  return result.type === 'success' ? result.data.idToken : null;
}
