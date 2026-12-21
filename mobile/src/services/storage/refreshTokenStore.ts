import * as Keychain from 'react-native-keychain';

/**
 * Keeps the refresh token in the Android Keystore / iOS Keychain. The access
 * token is never written to storage; it lives in memory only.
 */
const SERVICE = 'com.nissimatrimonial.app.session';

export const refreshTokenStore = {
  async save(refreshToken: string): Promise<void> {
    await Keychain.setGenericPassword('refresh-token', refreshToken, {
      service: SERVICE,
      accessible: Keychain.ACCESSIBLE.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
    });
  },

  async load(): Promise<string | null> {
    const entry = await Keychain.getGenericPassword({ service: SERVICE });
    return entry ? entry.password : null;
  },

  async clear(): Promise<void> {
    await Keychain.resetGenericPassword({ service: SERVICE });
  },
};
