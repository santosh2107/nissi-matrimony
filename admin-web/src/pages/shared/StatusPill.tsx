import './StatusPill.css';

type Tone = 'good' | 'warning' | 'bad' | 'neutral';

/** Which colour a state wears. The pill always shows its word as well. */
const TONES: Record<string, Tone> = {
  active: 'good',
  approved: 'good',
  shown: 'good',
  verified: 'good',
  paid: 'good',
  pending: 'warning',
  pending_approval: 'warning',
  draft: 'neutral',
  suspended: 'bad',
  banned: 'bad',
  deleted: 'bad',
  rejected: 'bad',
  hidden: 'neutral',
  switched_off: 'neutral',
};

export function StatusPill({ value, label }: { value: string | null | undefined; label: string }) {
  const tone = (value && TONES[value]) || 'neutral';
  return (
    <span className={`status-pill status-pill--${tone}`}>
      <span className="status-pill__dot" aria-hidden="true" />
      {label}
    </span>
  );
}
