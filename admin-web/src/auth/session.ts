/**
 * Whether the visitor may enter the portal.
 *
 * There is no staff sign-in until Sprint 2, so nobody is authenticated. The
 * bypass keeps the shell usable in local development only: `import.meta.env.DEV`
 * is false in every production build, whatever the flag says.
 *
 * This only decides what the browser shows. The API must authorize every
 * request itself.
 */
export function hasStaffSession(): boolean {
  return (
    import.meta.env.DEV && import.meta.env.VITE_DEV_AUTH_BYPASS === 'true'
  );
}
