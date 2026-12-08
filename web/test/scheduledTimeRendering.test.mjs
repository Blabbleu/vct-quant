import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { createServer } from "vite";
import react from "@vitejs/plugin-react";

test("scheduled time components agree at future, boundary and unknown times", async () => {
  const originalNow = Date.now;
  const now = Date.parse("2026-12-08T05:21:00Z");
  Date.now = () => now;
  const vite = await createServer({ configFile: false, plugins: [react()], cacheDir: "/tmp/vct-scheduled-time-test", server: { middlewareMode: true } });
  try {
    const { CountdownChip } = await vite.ssrLoadModule("/src/components/arena/Chip.tsx");
    const { default: EventHero } = await vite.ssrLoadModule("/src/components/matches/EventHero.tsx");
    const { default: ScheduledTimeBanner } = await vite.ssrLoadModule("/src/components/arena/ScheduledTimeBanner.tsx");
    const render = element => renderToStaticMarkup(React.createElement(MemoryRouter, null, element));
    for (const [start, expected] of [["2026-12-08T06:21:00Z", null], ["2026-12-08T05:21:00Z", "START TIME PASSED"], ["invalid", "START TIME UNKNOWN"], ["", "START TIME UNKNOWN"], [undefined, "START TIME UNKNOWN"]]) {
      const fixture = { match_id: 777946, start, team_a: "Alpha", team_b: "Bravo", series: "Final", tier: 1 };
      const ctx = { next: fixture, event: "Champions", phase: "", stages: [], matches: 1, days: 1, bestOf: [] };
      const chip = render(React.createElement(CountdownChip, { iso: start }));
      const hero = render(React.createElement(EventHero, { ctx, fixtures: [fixture], timeline: [], timelineLoading: false }));
      const banner = render(React.createElement(ScheduledTimeBanner, { iso: start, now }));
      for (const html of [chip, hero, banner]) {
        assert.doesNotMatch(html, /live-dot|>LIVE<|NaN|banner-arena-live|chip-arena-market/);
        if (expected) {
          assert.match(html, new RegExp(expected));
          assert.match(html, /Live status not verified/);
        }
      }
      assert.match(hero, /href="\/match\/777946"/);
      assert.match(banner, /banner-arena-upcoming/);
      if (!expected) {
        assert.match(chip, /T−1H/);
        assert.match(hero, /01H 00M 00S/);
        assert.match(banner, /KICK-OFF/);
      }
    }
  } finally {
    await vite.close();
    Date.now = originalNow;
  }
});

test("MatchCenter ticks before early returns and preserves the completed result branch", () => {
  const source = fs.readFileSync(new URL("../src/pages/MatchCenter.tsx", import.meta.url), "utf8");
  assert.ok(source.indexOf("const now = useNow(") < source.indexOf("if (!Number.isSafeInteger(id)"));
  assert.match(source, /finished \? <Banner kind="complete" text="MATCH COMPLETE" \/> : <ScheduledTimeBanner iso=\{start\} now=\{now\} \/>/);
  assert.match(source, /<ResultPanel r=\{result!\}/);
  assert.match(source, /relative\(start, now\)/);
  assert.match(source, /f\?\.start \?\? m\?\.scheduled_at/);
});
