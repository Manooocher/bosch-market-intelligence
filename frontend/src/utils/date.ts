/**
 * Date/time helpers shared across the frontend.
 */

/**
 * Hours elapsed since an ISO timestamp, rounded to the nearest whole hour.
 * Returns `null` when the input is missing or unparseable.
 *
 * @param iso ISO-8601 timestamp string (e.g. from the API), or null/empty.
 * @returns whole hours since the timestamp (never negative), or null.
 */
export function freshnessHours(iso: string | null): number | null {
  if (!iso) return null;
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return null;
  return Math.max(0, Math.round((Date.now() - t) / 3600000));
}

/** Time since an ISO timestamp, rounded down, for example "۳ ساعت پیش". An em-dash without a valid one. */
export function formatAge(iso: string | null): string {
  const minutes = iso ? Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000)) : NaN;
  if (Number.isNaN(minutes)) return '—';
  const words = new Intl.RelativeTimeFormat('fa-IR');
  if (minutes < 60) return words.format(-minutes, 'minute');
  if (minutes < 48 * 60) return words.format(-Math.floor(minutes / 60), 'hour');
  return words.format(-Math.floor(minutes / 1440), 'day');
}
