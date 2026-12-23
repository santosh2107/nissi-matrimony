import './Avatar.css';

/**
 * Stands in for a member with no photo: a plain outline of a man, a woman, or
 * a person when the gender is not known. Drawn here, so no image is fetched.
 */
export function Avatar({ gender, size = 48 }: { gender: string | null | undefined; size?: number }) {
  const kind = gender === 'male' || gender === 'female' ? gender : 'person';
  const label = kind === 'person' ? 'No photo' : `No photo (${kind})`;
  return (
    <svg
      className="avatar"
      width={size}
      height={size}
      viewBox="0 0 48 48"
      role="img"
      aria-label={label}>
      <title>{label}</title>
      {kind === 'female' && (
        // Long hair falls behind the head and onto the shoulders.
        <path className="avatar__hair" d="M13 21c0-8 5-13 11-13s11 5 11 13v11c-2-1-5-2-8-2h-6c-3 0-6 1-8 2z" />
      )}
      <circle className="avatar__figure" cx="24" cy="19" r="8" />
      <path className="avatar__figure" d="M8 48c0-10 7-16 16-16s16 6 16 16z" />
      {kind === 'male' && (
        // Short hair sits on top of the head only.
        <path className="avatar__hair" d="M16 18c0-6 4-9 8-9s8 3 8 9c-2-3-5-4-8-4s-6 1-8 4z" />
      )}
    </svg>
  );
}
