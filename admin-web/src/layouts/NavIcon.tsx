/**
 * Line icons for the sidebar, one per page, drawn on a 24-unit grid in the
 * current text colour. Decorative: the link's words name the page.
 */
const PATHS: Record<string, string[]> = {
  '/': ['M4 4h7v7H4z', 'M13 4h7v4h-7z', 'M13 10h7v10h-7z', 'M4 13h7v7H4z'],
  '/members': [
    'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
    'M2 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v1',
    'M16 3.5a4 4 0 0 1 0 7',
    'M19 14a5 5 0 0 1 3 5v2',
  ],
  '/profiles': ['M4 4h16v16H4z', 'M12 12a3 3 0 1 0 0-6 3 3 0 0 0 0 6z', 'M7 18a5 5 0 0 1 10 0'],
  '/verification': ['M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z', 'M8.5 12l2.5 2.5 4.5-5'],
  '/reports': ['M5 21V4', 'M5 4h12l-2 4 2 4H5'],
  '/audit-log': ['M6 3h9l4 4v14H6z', 'M14 3v5h5', 'M9 12h7', 'M9 16h7'],
  '/plans': ['M3 8l4.5 4L12 5l4.5 7L21 8l-2 11H5z'],
  '/payments': ['M3 6h18v12H3z', 'M3 10h18', 'M7 15h4'],
  '/coupons': ['M3 7h18v3a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4z', 'M10 7v10'],
  '/banners': ['M3 5h18v14H3z', 'M3 15l5-5 4 4 3-3 6 6', 'M15.5 9a1 1 0 1 0 0-.01'],
  '/pages': ['M6 3h12v18H6z', 'M9 8h6', 'M9 12h6', 'M9 16h4'],
  '/campaigns': ['M3 10v4h4l6 4V6L7 10z', 'M16 9a4 4 0 0 1 0 6', 'M19 6a8 8 0 0 1 0 12'],
  '/notice-wording': ['M6 17V11a6 6 0 0 1 12 0v6l2 2H4z', 'M10 21h4'],
  '/exports': ['M12 3v12', 'M7 10l5 5 5-5', 'M4 21h16'],
  '/master-data': ['M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z', 'M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6', 'M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3'],
  '/staff': ['M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z', 'M4 21a8 8 0 0 1 16 0', 'M17 3l1 2 2 .3-1.5 1.4.4 2.1-1.9-1-1.9 1 .4-2.1L14 5.3l2-.3z'],
  '/settings': [
    'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',
    'M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1',
  ],
};

export function NavIcon({ to }: { to: string }) {
  const paths = PATHS[to];
  if (!paths) {
    return null;
  }
  return (
    <svg
      className="sidebar__icon"
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true">
      {paths.map(d => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}
