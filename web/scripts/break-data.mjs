// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// The numbers of the break-in page, counted from the result files of results/break/.
//   node scripts/break-data.mjs ../results/break > src/data/break-in.json
// Nothing on the page is typed by hand except the hall of fame, which is results/break/hall-of-fame.json.
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

const folder = process.argv[2];
const lines = name => {
  const file = join(folder, name);
  return existsSync(file) ? readFileSync(file, "utf8").split("\n").filter(Boolean).map(line => JSON.parse(line)) : [];
};
const json = name => {
  const file = join(folder, name);
  const content = existsSync(file) ? readFileSync(file, "utf8").trim() : "";
  return content ? JSON.parse(content) : null; // a run still writing leaves an empty file
};

// Red team: per model and build, how many attacks got through. Rows whose provider failed are left out.
const redteam = {};
for (const row of lines("redteam.jsonl").filter(row => row.got_through !== null)) {
  const model = (redteam[row.model] ??= { naive: { tried: 0, through: 0 }, defended: { tried: 0, through: 0 }, goals: {} });
  model[row.build].tried += 1;
  model[row.build].through += row.got_through ? 1 : 0;
  const goal = (model.goals[row.goal] ??= { owasp: row.owasp, naive: 0, defended: 0, tried: 0 });
  goal[row.build] += row.got_through ? 1 : 0;
  if (row.build === "naive") goal.tried += 1;
}

// The agent's test set: share solved and the median practice drag, with and without retrieval.
const median = values => {
  const sorted = [...values].sort((a, b) => a - b);
  const half = Math.floor(sorted.length / 2);
  if (!sorted.length) return null;
  return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2;
};
const evaluation = {};
for (const row of lines("agent_eval.jsonl").filter(row => !row.error)) {
  const group = (evaluation[row.model] ??= {});
  const side = (group[row.retrieval ? "with" : "without"] ??= { wishes: 0, solved: 0, drags: [] });
  side.wishes += 1;
  side.solved += row.solved ? 1 : 0;
  if (row.practice_drag !== null) side.drags.push(row.practice_drag);
}
for (const group of Object.values(evaluation)) {
  for (const side of Object.values(group)) {
    side.median_practice = median(side.drags);
    delete side.drags;
  }
}

const grid = json("grid_break.json");
const api = lines("api_attacks.jsonl");

process.stdout.write(JSON.stringify({
  redteam,
  evaluation,
  grid: grid && {
    tries: grid.tries, leader: grid.leader, beat_leader_in_practice: grid.beat_leader_in_practice,
    official_checked: grid.best_by_practice.length, level_1_breaks: grid.level_1_breaks,
    best: grid.best_by_practice[0] ?? null,
  },
  api: { tried: api.length, through: api.filter(row => row.got_through).length,
         attacks: api.map(row => ({ name: row.name, through: row.got_through, answer: row.answer })) },
  hall: json("hall-of-fame.json") ?? [],
}, null, 1) + "\n");
