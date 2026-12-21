/**
 * Nissi Matrimonial brand palette.
 * Single source of truth — never inline a hex value in a screen/component.
 */
export const colors = {
  primary: '#B9284F',
  primaryDark: '#8C1E3C',
  primaryLight: '#F3DCE3',

  secondary: '#C9A24B',
  secondaryDark: '#A5812F',
  secondaryLight: '#F6ECD2',

  background: '#FFFBF8',
  surface: '#FFFFFF',

  textPrimary: '#241619',
  textSecondary: '#6B5A5E',
  textInverse: '#FFFFFF',
  textDisabled: '#B8ACAF',

  border: '#EADFE0',
  divider: '#F0E6E7',

  success: '#2E9E5B',
  warning: '#D98A2B',
  error: '#C0392B',
  info: '#2E7CD9',

  overlay: 'rgba(36, 22, 25, 0.5)',
  disabledBackground: '#F1EBEC',
} as const;

export type ColorToken = keyof typeof colors;
