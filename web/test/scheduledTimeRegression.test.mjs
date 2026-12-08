import test from "node:test";
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { createServer } from "vite";
import react from "@vitejs/plugin-react";

test("October fixture 777946 is not presented as live in December", async () => {
  const originalNow = Date.now;
  Date.now = () => Date.parse("2026-12-08T05:21:00Z");
  const vite = await createServer({ configFile: false, plugins: [react()], cacheDir: "/tmp/vct-scheduled-time-test", server: { middlewareMode: true } });
  try {
    const { CountdownChip } = await vite.ssrLoadModule("/src/components/arena/Chip.tsx");
    const { default: EventHero } = await vite.ssrLoadModule("/src/components/matches/EventHero.tsx");
    const fixture = { match_id: 777946, start: "2026-10-15T12:00:00Z", team_a: "Alpha", team_b: "Bravo", series: "Final", tier: 1 };
    const ctx = { next: fixture, event: "Champions", phase: "", stages: [], matches: 1, days: 1, bestOf: [] };
    const render = element => renderToStaticMarkup(React.createElement(MemoryRouter, null, element));
    const chip = render(React.createElement(CountdownChip, { iso: fixture.start }));
    const hero = render(React.createElement(EventHero, { ctx, fixtures: [fixture], timeline: [], timelineLoading: false }));
    for (const html of [chip, hero]) {
      assert.match(html, /START TIME PASSED/);
      assert.doesNotMatch(html, /live-dot|>LIVE</);
    }
  } finally {
    await vite.close();
    Date.now = originalNow;
  }
});
