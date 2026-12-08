import { when } from "../../lib/format";
import { scheduledTime } from "../../lib/scheduledTime";
import Banner from "./Banner";

export default function ScheduledTimeBanner({ iso, now }: { iso: string | null | undefined; now: number }) {
  const time = scheduledTime(iso, now);
  const text = time.state === "future" ? `KICK-OFF ${when(iso!)}` :
    time.state === "passed" ? "START TIME PASSED · Live status not verified" : "START TIME UNKNOWN · Live status not verified";
  return <Banner kind="upcoming" text={text} />;
}
