// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import type { Entry } from "../src/board.ts";
import { cargoOutline } from "../src/edit.ts";
import {
  buildLeaderboardIssueUrl, buildShareData, buildSharePost, buildShareUrls,
  highlightBeatenNames, shortModelName, SITE_URL,
} from "../src/share.ts";

const makeEntry = (id: string, name: string, drag: number): Entry => ({
  id, name, drag, official: null, repeats: null, points: id === "cargo" ? null : cargoOutline(12),
});

describe("social score sharing and leaderboard submission", () => {
  const bare = makeEntry("cargo", "Bare cargo", 1.551);
  const entries: Entry[] = [
    makeEntry("lfm3-1.7b-grpo", "LFM3 1.7B, taught here: + tunnel reward", 1.117),
    makeEntry("claude-fable", "Claude Fable", 1.125),
    makeEntry("gemini-4-neon-kaggle", "Gemini 4 Neon (Kaggle)", 1.130),
    makeEntry("claude-opus", "Claude Opus", 1.160),
    makeEntry("random-search", "Blind search", 1.277),
    bare,
  ];
  const notAi = new Set(["random-search"]);

  it("computes rank and beaten LLMs excluding bare cargo and non-AI baselines", () => {
    const data = buildShareData({
      playerName: "@alex",
      outline: cargoOutline(16),
      practiceDrag: 1.128,
      bare,
      entries,
      notAiIds: notAi,
      officialDrag: 1.119,
      officialSpread: 0.008,
    });
    expect(data.place).toBe(3);
    expect(data.of).toBe(6);
    expect(data.totalLlms).toBe(4);
    expect(data.beatenLlms.map(e => e.id)).toEqual(["gemini-4-neon-kaggle", "claude-opus"]);
    expect(highlightBeatenNames(data.beatenLlms, 3)).toEqual(["Gemini 4 Neon", "Claude Opus"]);
    expect(shortModelName("LFM3 1.7B, taught here: + tunnel reward")).toBe("LFM3 1.7B (tuned)");
  });

  it("builds a concise post under 280 chars and valid share URLs for every major platform", () => {
    const data = buildShareData({
      playerName: "Zuhal",
      outline: cargoOutline(16),
      practiceDrag: 1.112,
      bare,
      entries,
      notAiIds: notAi,
    });
    const post = buildSharePost(data, SITE_URL);
    expect(post.length).toBeLessThanOrEqual(280);
    expect(post).toContain("Rank #1 of 6");
    expect(post).toContain("Beat all 4 AI designers");
    expect(post).toContain(SITE_URL);

    const urls = buildShareUrls(data, post, SITE_URL);
    expect(urls.x).toMatch(/^https:\/\/x\.com\/intent\/tweet\?text=/);
    expect(urls.bluesky).toMatch(/^https:\/\/bsky\.app\/intent\/compose\?text=/);
    expect(urls.linkedin).toMatch(/^https:\/\/www\.linkedin\.com\/feed\/\?shareActive=true&text=/);
    expect(urls.threads).toMatch(/^https:\/\/www\.threads\.net\/intent\/post\?text=/);
    expect(urls.reddit).toMatch(/^https:\/\/www\.reddit\.com\/submit\?/);
    expect(urls.hackernews).toMatch(/^https:\/\/news\.ycombinator\.com\/submitlink\?/);
    expect(urls.whatsapp).toMatch(/^https:\/\/wa\.me\/\?text=/);
    expect(urls.telegram).toMatch(/^https:\/\/t\.me\/share\/url\?/);
    expect(urls.email).toMatch(/^mailto:\?subject=/);

    const issue = buildLeaderboardIssueUrl(data, SITE_URL);
    expect(issue).toContain("github.com/zuhalsicim/tunnel-taught/issues/new");
    expect(issue).toContain("shape%3D");
  });
});
