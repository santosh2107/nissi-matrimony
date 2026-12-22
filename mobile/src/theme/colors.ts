/**
 * Nissi Matrimony brand palette, taken from the client's logo: plum for the
 * name, gold for the rings and cross.
 * Single source of truth — never inline a hex value in a screen/component.
 */
export const colors = {
  primary: '#7F0260',
  primaryDark: '#540352',
  primaryLight: '#F6E3EF',

  secondary: '#D9A21B',
  secondaryDark: '#B07A05',
  secondaryLight: '#FBF0D0',

  background: '#FFFAFC',
  surface: '#FFFFFF',

  textPrimary: '#2B0F27',
  textSecondary: '#6E5868',
  textInverse: '#FFFFFF',
  textDisabled: '#BBA9B6',

  border: '#ECDCE7',
  divider: '#F4E9F0',

  success: '#2E9E5B',
  warning: '#C77A12',
  error: '#C0392B',
  info: '#2E7CD9',

  overlay: 'rgba(43, 15, 39, 0.5)',
  disabledBackground: '#F3EAF0',
} as const;

export type ColorToken = keyof typeof colors;
