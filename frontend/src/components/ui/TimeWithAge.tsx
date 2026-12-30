import { useEffect, useReducer } from 'react';
import { formatDate } from '../../utils/format';
import { formatAge } from '../../utils/date';

/** A time and its age. The age stays right while the page is open. */
export function TimeWithAge({ at }: { at: string | null }) {
  const [, tick] = useReducer((n: number) => n + 1, 0);
  useEffect(() => {
    const timer = setInterval(tick, 60_000);
    return () => clearInterval(timer);
  }, []);
  return <span>{at ? `${formatDate(at)} (${formatAge(at)})` : '—'}</span>;
}
