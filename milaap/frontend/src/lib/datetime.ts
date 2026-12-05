/** Format ISO timestamps consistently in Pakistan time (Asia/Karachi), e.g. "5 Dec, 3:40 pm". */
export function formatKarachiTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString('en-GB', {
    timeZone: 'Asia/Karachi',
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  });
}
