// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
// Writes src/data/exam.json from the first sitting of the exam: for every designer the middle one of its scored
// attempts, with its best official drag and the number of its attempts next to it. The best of n attempts gets better with n alone,
// and the designers did not all have the same n, so the page shows a typical attempt and not the best one.
// The outlines come from the attempt files, the order of the designers from the board that
// scripts/exam_board.py made of the same files, and the bare cargo from the referee's own run.
// An attempt that an earlier judge scored is shown with what today's judge says about its outline: its
// line in the file of scripts/rescore_exam.py, the same line the board counts.
// usage: node scripts/exam-data.mjs <folder with the attempt files> <exam_rescored.jsonl> <exam_board.json> <trial_official.json>
import fs from "node:fs";
import path from "node:path";

// The board's rows that were sat before the board was open name her as their entrant (results/exam_entries.json).
const OWNER = "zuhalsicim";
const NAMES = {
  "claude-fable": "Claude Fable",
  "claude-opus": "Claude Opus",
  "claude-sonnet": "Claude Sonnet",
  "claude-haiku": "Claude Haiku",
  "gemini-3.8-flash": "Gemini 3.8 Flash",
  "gemini-4-hydrogen": "Gemini 4 Hydrogen",
  "gemini-3.8-flash-kaggle": "Gemini 3.8 Flash (Kaggle)",
  "gemma-4-31b-kaggle": "Gemma 4 31B (Kaggle)",
  "gpt-5.4-nano-2026-03-17-kaggle": "GPT-5.4 nano (Kaggle)",
  "grok-4.7-heavy-chat": "Grok 4.7 Heavy (chat window)",
  "command-a-plus": "Command A+",
  "deepseek-v4-pro": "DeepSeek V4 Pro",
  "nemotron-3-ultra": "Nemotron 3 Ultra",
  "gpt-oss-120b-cerebras": "gpt-oss-120b (Cerebras)",
  "gpt-oss-120b": "gpt-oss-120b (Cloudflare)",
  "gpt-oss-120b-kaggle": "gpt-oss-120b (Kaggle)",
  "gpt-6.2-sol-kaggle": "GPT-6.2 Sol (Kaggle)",
  "gpt-6.2-astra-kaggle": "GPT-6.2 Astra (Kaggle)",
  "qwen-3.8-27b-cerebras-medium": "Qwen 3.8 27B (Cerebras, medium effort)",
  "kimi-k3.1-pro-nvidia": "Kimi K3.1 Pro (NVIDIA)",
  "claude-opus-5-5-kaggle": "Claude Opus 5.5 (Kaggle)",
  "gemini-4-argon-kaggle": "Gemini 4 Argon (Kaggle)",
  "grok-4.7-kaggle": "Grok 4.7 (Kaggle)",
  "claude-haiku-5-5-kaggle": "Claude Haiku 5.5 (Kaggle)",
  "claude-sonnet-5-5-kaggle": "Claude Sonnet 5.5 (Kaggle)",
  "gemini-4-hydrogen-kaggle": "Gemini 4 Hydrogen (Kaggle)",
  "gemini-4-neon-kaggle": "Gemini 4 Neon (Kaggle)",
  "mistral-small-3.1": "Mistral Small 3.1",
  "llama-4-scout": "Llama 4 Scout",
  "llama-3.3-70b": "Llama 3.3 70B",
  "lfm3-1.7b": "LFM3 1.7B (as it comes)",
  "lfm3-1.7b-sft": "LFM3 1.7B, taught here: supervised",
  "lfm3-1.7b-grpo": "LFM3 1.7B, taught here: + tunnel reward",
  "lfm3-1.7b-fair-sft": "LFM3 1.7B, taught, no home advantage: supervised",
  "lfm3-1.7b-fair-grpo": "LFM3 1.7B, taught, no home advantage: + tunnel reward",
  "qwen3.5-4b": "Qwen3.5 4B (as it comes)",
  "qwen3.5-4b-fair-sft": "Qwen3.5 4B, taught, no home advantage: supervised",
  "qwen3.5-4b-fair-grpo": "Qwen3.5 4B, taught, no home advantage: + tunnel reward",
  "random-search": "Blind search",
};

// Drag of the cargo alone in the quick tunnel. tests/slow checks that the page's solver agrees.
const BARE_CARGO_DRAG = 1.5513;

const note = (judge, runs) => "First sitting of the exam, 5 and 6 December 2026. An attempt is " + runs + " tunnel runs, and its best run is scored officially. The sitting found five weak spots in the judge itself; they are closed, and both drags of a row are what the judge of today measures for the outline of that sitting. An outline that the rules of today refuse has no score. Each row is the middle one of a designer's scored attempts: as many of them were better as were worse, and with an even number it is the worse of the two in the middle. \"Best of n\" is its best official drag and the number of its attempts, those without a score included. Blind search draws every shape by chance. Reynolds number 100. \"Here\" is the quick tunnel of this page: 12 cells per cargo diameter and one position of the body on the grid. \"Official\" is the referee: " + judge.cells + " cells per diameter, curved walls, the mean of " + judge.positions.length + " positions on the grid, and after the ± sign half the spread between them. This is one task with five attempts or fewer per hosted model and ten for each row taught here, so it is not a ranking of models.";

const [attemptsDir, rescoredFile, boardFile, officialFile] = process.argv.slice(2);
if (!attemptsDir || !rescoredFile || !boardFile || !officialFile) {
  console.error("usage: node scripts/exam-data.mjs <folder with the attempt files> <exam_rescored.jsonl> <exam_board.json> <trial_official.json>");
  process.exit(1);
}

const readJson = file => JSON.parse(fs.readFileSync(file, "utf8"));
// Six decimals: the page rounds to three, and a number already rounded to four can round the wrong way
// from there (1.184453 became 1.1845 and then 1.185).
const round = value => Math.round(value * 1e6) / 1e6;

const linesOf = file => fs.readFileSync(file, "utf8").split("\n").filter(line => line.trim()).map(line => JSON.parse(line));
const keyOf = record => [record.designer, record.task, record.attempt].join(" ");
const measuredAgain = new Map(linesOf(rescoredFile).map(line => [keyOf(line), line]));

const board = readJson(boardFile);

/**
 * Every line a designer's file holds for the task, the attempts that never reached it included. An attempt
 * that an earlier judge scored carries what the board's judge measured for its outline, as on the board
 * itself. Without that measurement there is no page.
 */
function recordsOf(id, task) {
  return linesOf(path.join(attemptsDir, id + ".jsonl"))
    .filter(record => record.task === task)
    .map(record => {
      if (!record.ok || (record.judge ?? 1) === board.judge) return record;
      const again = measuredAgain.get(keyOf(record));
      if (again?.judge !== board.judge) {
        throw new Error(id + ", attempt " + record.attempt + ": not measured by judge " + board.judge
          + " yet. Run scripts/rescore_exam.py and write the board again.");
      }
      // What the earlier judge said about the outline goes: a line without a score must not keep one.
      const { drag, spread, bare_drag, ...kept } = record;
      return { ...kept, ...again };
    });
}

/** The attempts that reached a designer, best first: the scored ones by official drag, then those without a score. */
function attemptsOf(id, task) {
  const reached = recordsOf(id, task).filter(attempt => "turns" in attempt);
  const scored = reached.filter(attempt => attempt.ok).sort((a, b) => a.drag - b.drag);
  return [...scored, ...reached.filter(attempt => !attempt.ok)];
}

const referee = readJson(officialFile);
const cargo = referee.entries.cargo;

// The board and the attempt files are two files. A board older than the files would put its order next to
// their numbers, or leave out a designer whose first attempt came after it was written.
const AGAIN = " Write the board again with scripts/exam_board.py.";
const onBoard = new Set(board.board.map(row => row.designer));
for (const file of fs.readdirSync(attemptsDir).filter(name => name.endsWith(".jsonl"))) {
  const id = path.basename(file, ".jsonl");
  if (!onBoard.has(id) && recordsOf(id, board.task).length) {
    throw new Error(id + ": its file holds attempts and the board has no row for it." + AGAIN);
  }
}

const entries = [{
  id: "cargo", name: "Bare cargo", drag: BARE_CARGO_DRAG,
  official: { drag: cargo.drag, spread: cargo.spread }, repeats: null, points: null,
}];
for (const row of board.board) {
  const attempts = attemptsOf(row.designer, board.task);
  const scored = attempts.filter(attempt => attempt.ok);
  if (attempts.length !== row.attempts || scored.length !== row.scored) {
    throw new Error(row.designer + ": the board counts " + row.scored + " scored of " + row.attempts
      + " attempts, its file holds " + scored.length + " of " + attempts.length + "." + AGAIN);
  }
  if (!row.scored) continue;
  // An entry of the open board (DECISIONS.md, entry 34) is shown under the name it was entered with: its
  // entrant cannot add one here, because an entry changes no code. The owner's own rows still need a name.
  // Object.hasOwn: a designer called "constructor" must not find the name of Object's own.
  const open = Boolean(row.by) && row.by !== OWNER;
  const name = Object.hasOwn(NAMES, row.designer) ? NAMES[row.designer] : (open ? row.designer : null);
  if (!name) throw new Error("no name on the page for " + row.designer);
  // The board's median is over the attempts with a score, and so is the middle one here: an attempt without a
  // score has no outline that the page could put into its tunnel.
  const middle = scored[Math.floor(scored.length / 2)];
  // The page's tunnel is the practice judge of today. An outline measured again has that judge's drag.
  const quick = "practice_again" in middle ? middle.practice_again : middle.practice_drag;
  if (quick === null) throw new Error(row.designer + ": the quick tunnel does not finish its middle outline, and the page cannot show that.");
  entries.push({
    id: row.designer, name, drag: round(quick),
    official: { drag: round(middle.drag), spread: round(middle.spread) },
    repeats: { attempts: attempts.length, best: round(scored[0].drag) }, points: middle.points,
    // The page's descriptions count the designers this project sat; an open entry comes on top.
    ...(open ? { open: true } : {}),
  });
}

// One entry per line keeps the file readable and its diffs small.
const json = [
  "{",
  '  "note": ' + JSON.stringify(note(referee.judge, board.runs_per_attempt)) + ",",
  '  "entries": [',
  entries.map(entry => "    " + JSON.stringify(entry)).join(",\n"),
  "  ]",
  "}",
  "",
].join("\n");

const target = path.join(import.meta.dirname, "..", "src", "data", "exam.json");
fs.mkdirSync(path.dirname(target), { recursive: true });
fs.writeFileSync(target, json);
console.log(entries.map(entry => entry.name + " " + entry.drag).join(" | "));
