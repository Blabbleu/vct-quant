export type ScheduledTime = { state: "future"; diffMs: number } | { state: "passed" } | { state: "unknown" };

export function scheduledTimeFromDiff(diffMs: number): ScheduledTime {
  if (!Number.isFinite(diffMs)) return { state: "unknown" };
  return diffMs > 0 ? { state: "future", diffMs } : { state: "passed" };
}

export function scheduledTime(iso: string | null | undefined, now: number): ScheduledTime {
  if (!iso || !iso.trim()) return { state: "unknown" };
  return scheduledTimeFromDiff(new Date(iso).getTime() - now);
}
