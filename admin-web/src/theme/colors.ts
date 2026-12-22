/**
 * Nissi Matrimony brand palette — mirrors mobile/src/theme/colors.ts.
 * Backed by the CSS custom properties defined in src/index.css.
 */
export const colors = {
  primary: 'var(--color-primary)',
  primaryDark: 'var(--color-primary-dark)',
  primaryLight: 'var(--color-primary-light)',

  secondary: 'var(--color-secondary)',
  secondaryDark: 'var(--color-secondary-dark)',

  background: 'var(--color-background)',
  surface: 'var(--color-surface)',

  textPrimary: 'var(--color-text-primary)',
  textSecondary: 'var(--color-text-secondary)',

  border: 'var(--color-border)',

  success: 'var(--color-success)',
  warning: 'var(--color-warning)',
  error: 'var(--color-error)',

  overlay: 'var(--color-overlay)',
} as const;
