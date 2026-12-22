import type { Segment } from '../../services/api';
import { humanize } from '../profiles/labels';

/** "Female members, premium only, in Kerala" */
export function describeSegment(segment: Segment): string {
  const parts = [
    segment.gender ? `${humanize(segment.gender)} members` : 'All members',
    segment.membership !== 'any' ? `${segment.membership} only` : '',
    segment.active_within_days ? `active in the last ${segment.active_within_days} days` : '',
    segment.states.length ? `in ${segment.states.join(', ')}` : '',
  ];
  return parts.filter(Boolean).join(', ');
}
