/* eslint-env jest */

// Native modules do not exist under Jest. The keychain keeps one entry in memory.
jest.mock('react-native-keychain', () => {
  let entry = null;
  return {
    ACCESSIBLE: { WHEN_UNLOCKED_THIS_DEVICE_ONLY: 'device-only' },
    setGenericPassword: jest.fn(async (username, password) => {
      entry = { username, password };
      return true;
    }),
    getGenericPassword: jest.fn(async () => entry ?? false),
    resetGenericPassword: jest.fn(async () => {
      entry = null;
      return true;
    }),
  };
});

jest.mock('@react-native-google-signin/google-signin', () => ({
  GoogleSignin: {
    configure: jest.fn(),
    hasPlayServices: jest.fn(async () => true),
    signOut: jest.fn(async () => null),
    signIn: jest.fn(async () => ({ type: 'cancelled', data: null })),
  },
}));

// The real provider renders nothing until the device reports its insets.
jest.mock(
  'react-native-safe-area-context',
  () => require('react-native-safe-area-context/jest/mock').default,
);

jest.mock('react-native-image-picker', () => ({
  launchImageLibrary: jest.fn(async () => ({ didCancel: true })),
}));

// The chat socket never connects under Jest; chat tests pass their own fake.
global.WebSocket = class {
  send() {}
  close() {}
};
