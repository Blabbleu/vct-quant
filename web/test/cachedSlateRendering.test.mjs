import test from "node:test";
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { createServer } from "vite";
import react from "@vitejs/plugin-react";

const line = "No upcoming fixtures are available in the current cached slate.";
const render = element => renderToStaticMarkup(React.createElement(MemoryRouter, null, element));
const result = {
  match_id: 1, tier: 1, event: "Event", series: "Final", best_of: 3,
  scheduled_at: "2026-10-14T11:00:00Z", forecast_at: "2026-10-14T11:00:00Z",
  team_a: "Recent Alpha", team_b: "Recent Bravo", team_a_key: "a", team_b_key: "b",
  team_a_id: 1, team_b_id: 2, logo_a: null, logo_b: null, tag_a: null, tag_b: null,
  p_a: 0.6, market_a: null, url: null, log_loss: 0.5, favourite_won: true,
  result: { status: "verified", reason: null, winner: "a", maps_a: 2, maps_b: 0,
    maps: [], maps_complete: true, pre_start_winner_p: null, completed_on: "2026-10-14T11:00:00Z", source_url: null, as_of: null },
};

test("empty MatchesView and UpNext retain results and describe only the cached slate", async () => {
  const now = Date.now;
  Date.now = () => Date.parse("2026-10-15T12:00:00Z");
  const vite = await createServer({ configFile: false, plugins: [react()], cacheDir: "/tmp/vct-cached-slate-test", server: { middlewareMode: true } });
  try {
    const { default: MatchesView } = await vite.ssrLoadModule("/src/components/matches/MatchesView.tsx");
    const results = { data: { rows: [result], verified: 1, unverified: 0, by_tier: {}, note: "" }, error: null, loading: false };
    const html = render(React.createElement(MatchesView, { data: { fixtures: [], rankings: [] }, results,
      champions: { data: null, error: null, loading: false }, event: "expired event", setEvent: () => {} }));
    assert.equal(html.split(line).length - 1, 2);
    assert.match(html, /NO CACHED FIXTURES/);
    assert.match(html, /Recent Alpha/);
    assert.match(html, /Recent Bravo/);
    assert.match(html, /href="\/results"/);
    assert.doesNotMatch(html, /no event is scheduled|next known event|no upcoming matches are currently scheduled/i);
  } finally { await vite.close(); Date.now = now; }
});

test("Home renders loading, error, and successful empty cache distinctly", async () => {
  const vite = await createServer({ configFile: false, plugins: [react()], cacheDir: "/tmp/vct-cached-slate-test", server: { middlewareMode: true } });
  const originalFetch = globalThis.fetch;
  try {
    const { default: Home } = await vite.ssrLoadModule("/src/pages/Home.tsx");
    const { store, URLS } = await vite.ssrLoadModule("/src/lib/api.ts");
    const home = () => render(React.createElement(Home));
    const loading = home();
    assert.match(loading, /Loading forecasts/);
    assert.ok(!loading.includes(line));
    globalThis.fetch = async () => ({ ok: false, status: 503 });
    await store.load(URLS.snapshot);
    const error = home();
    assert.match(error, /REACH THE DATA DESK/);
    assert.ok(!error.includes(line));
    globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ fixtures: [], rankings: [] }) });
    await store.load(URLS.snapshot, { force: true });
    const empty = home();
    assert.match(empty, /No cached fixtures/);
    assert.match(empty, /NO CACHED FIXTURES/);
    assert.equal(empty.split(line).length - 1, 2);
    assert.doesNotMatch(empty, /no Tier 1 match is scheduled|forecasts resume|between scheduled/i);
    assert.match(empty, /href="\/matches"/);
  } finally { globalThis.fetch = originalFetch; await vite.close(); }
});

test("empty UpNext describes the cached slate and links to matches", async () => {
  const vite = await createServer({ configFile: false, plugins: [react()], cacheDir: "/tmp/vct-cached-slate-test", server: { middlewareMode: true } });
  try {
    const { UpNext } = await vite.ssrLoadModule("/src/components/matches/RailPanels.tsx");
    const html = render(React.createElement(UpNext, { fixtures: [] }));
    assert.ok(html.includes(line));
    assert.match(html, /href="\/matches"/);
  } finally { await vite.close(); }
});
