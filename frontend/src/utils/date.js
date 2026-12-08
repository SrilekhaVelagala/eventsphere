/**
 * Returns the local date as a 'YYYY-MM-DD' formatted string.
 * Uses local timezone (not UTC), preventing date-shift issues for non-UTC timezones (e.g. India UTC+5:30).
 */
export function getLocalDateISO(d = new Date()) {
  const date = d instanceof Date ? d : new Date(d);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export const todayISO = () => getLocalDateISO();

export function daysFromTodayISO(days = 0) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return getLocalDateISO(d);
}
