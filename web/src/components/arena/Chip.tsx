import type { ReactNode } from "react";
import { useNow } from "../../lib/useNow";
import { scheduledTime } from "../../lib/scheduledTime";

export type ChipVariant = "default" | "model" | "market" | "result" | "ghost";

/** Slanted chip/tag used throughout (LOW DATA, UPSET, WIN, status). */
export function Chip({ variant = "default", children }: { variant?: ChipVariant; children: ReactNode }) {
  return (
    <span className={`chip-arena slant chip-arena-${variant}`}>
      <span>{children}</span>
    </span>
  );
}

/** T-14H / T-3D countdown to scheduled kick-off. */
export function CountdownChip({ iso }: { iso: string | null | undefined }) {
  const time = scheduledTime(iso, useNow(30_000));
  if (time.state !== "future") return <Chip variant="ghost">{time.state === "passed" ? "START TIME PASSED" : "START TIME UNKNOWN"} · Live status not verified</Chip>;
  const hours = time.diffMs / 3_600_000;
  const label = hours < 48 ? `T\u2212${Math.max(1, Math.ceil(hours))}H` : `T\u2212${Math.ceil(hours / 24)}D`;
  return <Chip variant="default"><span className="num">{label}</span></Chip>;
}
