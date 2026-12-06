// Writes src/data/exam.json from the first sitting of the exam: for every designer its middle attempt, with its
// best official drag and the number of its attempts next to it. The best of n attempts gets better with n alone,
// and the designers did not all have the same n, so the page shows a typical attempt and not the best one.
// The outlines come from the attempt files, the order of the designers from the board that
// scripts/exam_board.py made of the same files, and the bare cargo from the referee's own run.
// usage: node scripts/exam-data.mjs <folder with the attempt files> <exam_board.json> <trial_official.json>
import fs from "node:fs";
import path from "node:path";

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
  "claude-opus-5-5-kaggle": "Claude Opus 5.5 (Kaggle)",
  "gemini-4-argon-kaggle": "Gemini 4 Argon (Kaggle)",
  "grok-4.7-kaggle": "Grok 4.7 (Kaggle)",
  "mistral-small-3.1": "Mistral Small 3.1",
  "llama-4-scout": "Llama 4 Scout",
  "llama-3.3-70b": "Llama 3.3 70B",
  "random-search": "Blind search",
};

// Drag of the cargo alone in the quick tunnel. tests/slow checks that the page's solver agrees.
const BARE_CARGO_DRAG = 1.558;

const note = (judge, runs) => "First sitting of the exam, 5 and 6 December 2026. An attempt is " + runs + " tunnel runs, and its best run is scored officially. Each row is the middle attempt of a designer: as many of its attempts were better as were worse, and with an even number it is the worse of the two in the middle. \"Best of n\" is its best official drag and the number of its attempts, those without a score included. Blind search draws every shape by chance. Reynolds number 100. \"Here\" is the quick tunnel of this page: 12 cells per cargo diameter and one position of the body on the grid. \"Official\" is the referee: " + judge.cells + " cells per diameter, curved walls, the mean of " + judge.positions.length + " positions on the grid, and after the ± sign half the spread between them. This is one task with five attempts or fewer per model, so it is not a ranking of models.";

const [attemptsDir, boardFile, officialFile] = process.argv.slice(2);
if (!attemptsDir || !boardFile || !officialFile) {
  console.error("usage: node scripts/exam-data.mjs <folder with the attempt files> <exam_board.json> <trial_official.json>");
  process.exit(1);
}

const readJson = file => JSON.parse(fs.readFileSync(file, "utf8"));
// Six decimals: the page rounds to three, and a number already rounded to four can round the wrong way
// from there (1.184453 became 1.1845 and then 1.185).
const round = value => Math.round(value * 1e6) / 1e6;

/** Every line a designer's file holds for the task, the attempts that never reached it included. */
function recordsOf(id, task) {
  return fs.readFileSync(path.join(attemptsDir, id + ".jsonl"), "utf8").split("\n")
    .filter(line => line.trim())
    .map(line => JSON.parse(line))
    .filter(record => record.task === task);
}

/** The attempts that reached a designer, best first: the scored ones by official drag, then those without a score. */
function attemptsOf(id, task) {
  const reached = recordsOf(id, task).filter(attempt => "turns" in attempt);
  const scored = reached.filter(attempt => attempt.ok).sort((a, b) => a.drag - b.drag);
  return [...scored, ...reached.filter(attempt => !attempt.ok)];
}

const board = readJson(boardFile);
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
  if (!NAMES[row.designer]) throw new Error("no name on the page for " + row.designer);
  const middle = attempts[Math.floor(attempts.length / 2)];
  if (!middle.ok) throw new Error(row.designer + ": its middle attempt has no score, and the page cannot show that.");
  entries.push({
    id: row.designer, name: NAMES[row.designer], drag: round(middle.practice_drag),
    official: { drag: round(middle.drag), spread: round(middle.spread) },
    repeats: { attempts: attempts.length, best: round(scored[0].drag) }, points: middle.points,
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
