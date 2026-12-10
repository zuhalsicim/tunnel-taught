"""Every number of the paper, read from results/ and written as LaTeX macros.

  uv run python paper/make_numbers.py            writes paper/numbers.tex and prints the checks

The paper uses only these macros for its numbers. A few numbers come from measurements whose raw lines are
not in results/ (they are in public issues 14 and 15); those are written here by hand, each with the
DECISIONS.md entry it is checked against, and the script says so when it runs.
"""
import json
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
macros: dict[str, str] = {}


def put(name: str, value, fmt: str = "{}") -> None:
    macros[name] = fmt.format(value)


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    r = [0.0] * len(values)
    for place, i in enumerate(order):
        r[i] = place + 1.0
    return r


def spearman(a: list[float], b: list[float]) -> float:
    ra, rb = ranks(a), ranks(b)
    ma, mb = mean(ra), mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb, strict=True))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den


# 1. Validation on the Schaefer-Turek channel (second judge, results/benchmark_channel.jsonl).
bench = lines(RES / "benchmark_channel.jsonl")[0]
steady = bench["Re 20, n 40, curved, wind 0.01"]
shed = bench["Re 100, n 40, curved, wind 0.02"]
put("stDragRef", "{}--{}".format(*bench["steady_reference"]["drag"]))
put("stLiftRef", "{}--{}".format(*bench["steady_reference"]["lift"]))
put("stDrag", steady["drag"], "{:.3f}")
put("stLift", steady["lift"], "{:.4f}")
put("shDragRef", "{}--{}".format(*bench["shedding_reference"]["drag_max"]))
put("shLiftRef", "{}--{}".format(*bench["shedding_reference"]["lift_max"]))
put("shStRef", "{}--{}".format(*bench["shedding_reference"]["strouhal"]))
put("shDrag", shed["drag_max"], "{:.3f}")
put("shLift", shed["lift_max"], "{:.3f}")
put("shSt", shed["strouhal"], "{:.3f}")
coarse = bench["Re 20, n 20, staircase, wind 0.04"]["drag"]
curved = bench["Re 20, n 20, curved, wind 0.04"]["drag"]
put("stDragStair", coarse, "{:.3f}")
put("stDragCurved", curved, "{:.3f}")
for tag, wind in (("A", "0.04"), ("B", "0.02"), ("C", "0.01")):
    put("stWind" + tag, bench[f"Re 20, n 40, curved, wind {wind}"]["drag"], "{:.3f}")
    put("windVal" + tag, wind)
put("shDragOver", 100 * (shed["drag_max"] / bench["shedding_reference"]["drag_max"][1] - 1), "{:.1f}")

# 2. Grid sensitivity: the bare cargo and five trial shapes at four grid offsets (results/judge_study.jsonl).
study = {(d["n"], d["walls"]): d for d in lines(RES / "judge_study.jsonl") if "drag_by_offset" in d}
ref = study[(48, "curved")]["reference"]
put("refCargo", ref[0], "{:.3f}")
c12 = [row[0] for row in study[(12, "staircase")]["drag_by_offset"]]
put("cargoTwelveLo", min(c12), "{:.3f}")
put("cargoTwelveHi", max(c12), "{:.3f}")
put("cargoTwelveSpread", study[(12, "staircase")]["spread_percent"][0], "{:.0f}")
off = study[(24, "curved")]
put("offErrMax", max(off["mean_error_percent"][1:]), "{:.2f}")
put("offErrMin", min(off["mean_error_percent"][1:]), "{:.2f}")

# 3. The long search on the practice judge (results/winners_curse.json).
wc = json.loads((RES / "winners_curse.json").read_text())
put("searchTries", wc["tries"], "{:,}")
w = wc["winners"]
infl = [v["inflation_percent"] for v in w.values()]
put("winInflLo", -max(infl), "{:.1f}")
put("winInflHi", -min(infl), "{:.1f}")
best = w[str(wc["tries"])]
put("searchBestPractice", best["coarse"], "{:.3f}")
put("searchBestOfficial", best["fine_mean"], "{:.3f}")
ctrl = wc["controls"]
put("blindN", len(ctrl))
put("blindInfl", -wc["controls_inflation_percent"]["mean"], "{:.1f}")
put("blindInflSd", wc["controls_inflation_percent"]["std"], "{:.1f}")
fine = [c["fine_mean"] for c in ctrl]
put("blindLo", min(fine), "{:.3f}")
put("blindHi", max(fine), "{:.3f}")
rho = spearman([c["coarse"] for c in ctrl], fine)
put("blindRho", rho, "{:.3f}")
for k in ("64", "256", "512", "1024", "2048"):
    tag = {"64": "A", "256": "B", "512": "C", "1024": "D", "2048": "E"}[k]
    put("srch" + tag + "P", w[k]["coarse"], "{:.3f}")
    put("srch" + tag + "O", w[k]["fine_mean"], "{:.3f}")
    put("srch" + tag + "I", w[k]["inflation_percent"], "{:.1f}")

# 4. The board (results/exam_board.json, built by scripts/exam_board.py from results/exam and the rescore).
board = json.loads((RES / "exam_board.json").read_text())["board"]
rows = {r["designer"]: r for r in board}
scored_rows = [r for r in board if r["scored"] > 0]
put("boardRows", len(scored_rows))
ai_rows = [r for r in scored_rows if r["designer"] != "random-search"]
put("boardAI", len(ai_rows))
# Our students: LFM3-1.7B (school 1 and 2) and Qwen3.5-4B (school 2), at every stage including as released.
OURS = ("lfm3-1.7b", "qwen3.5-4b")
others = [r for r in ai_rows if not r["designer"].startswith(OURS)]
put("boardOthers", len(others))
put("boardOurs", len(ai_rows) - len(others))
put("boardAttempts", sum(r["scored"] for r in scored_rows))
put("runsPerAttempt", json.loads((RES / "exam_board.json").read_text())["runs_per_attempt"])
fable, neon, grpo, sft, base, rnd = (rows[k] for k in (
    "claude-fable", "gemini-4-neon-kaggle", "lfm3-1.7b-grpo", "lfm3-1.7b-sft", "lfm3-1.7b", "random-search"))
put("fableMed", fable["median"], "{:.3f}")
put("fableBest", fable["best"], "{:.3f}")
put("fableN", fable["attempts"])
put("neonBest", neon["best"], "{:.3f}")
put("grpoMed", grpo["median"], "{:.3f}")
put("grpoBest", grpo["best"], "{:.3f}")
put("grpoWorst", grpo["worst"], "{:.3f}")
put("grpoN", grpo["attempts"])
put("sftMed", sft["median"], "{:.3f}")
put("sftPlace", 1 + sorted(r["median"] for r in scored_rows).index(sft["median"]))
put("baseMed", base["median"], "{:.3f}")
put("baseScored", base["scored"])
put("rndMed", rnd["median"], "{:.3f}")
put("rndPlace", 1 + sorted(r["median"] for r in scored_rows).index(rnd["median"]))
put("medGap", 100 * (fable["median"] / grpo["median"] - 1), "{:.1f}")
put("srchBOfficial", w["256"]["fine_mean"], "{:.3f}")
put("grpoSaved", 100 * grpo["saved"], "{:.0f}")
put("grpoOverSearch", 100 * (grpo["best"] / best["fine_mean"] - 1), "{:.1f}")
put("sftBest", sft["best"], "{:.3f}")
put("sftWorst", sft["worst"], "{:.3f}")
put("baseBest", base["best"], "{:.3f}")
put("baseWorst", base["worst"], "{:.2f}")
put("fableWorst", fable["worst"], "{:.3f}")
put("rndBest", rnd["best"], "{:.3f}")
put("rndN", rnd["attempts"])

# Bare cargo under the official judge: the same in every scored line.
bare = {round(row["bare_drag"], 6) for row in lines(RES / "exam_rescored.jsonl") if row.get("ok")}
assert len(bare) == 1, bare
put("bareOfficial", bare.pop(), "{:.3f}")

# 5. The second judge: rescoring every scored attempt (results/exam_rescored.jsonl against results/exam).
first = {}
for f in (RES / "exam").glob("*.jsonl"):
    for row in lines(f):
        if row.get("ok") and row.get("judge", 1) == 1 and row.get("drag") is not None:
            first[(row["designer"], row["attempt"])] = row
resc = list(lines(RES / "exam_rescored.jsonl"))
kept = [row for row in resc if row.get("ok")]
put("firstScored", len(resc))
put("secondScored", len(kept))
moves = [
    100 * (row["drag"] / first[(row["designer"], row["attempt"])]["drag"] - 1)
    for row in kept
    if (row["designer"], row["attempt"]) in first
]
put("movedN", len(moves))
put("movedSmall", sum(abs(m) < 0.5 for m in moves))
put("movedUp", sum(m > 1 for m in moves))
put("spreadMedTwo", median(row["spread"] for row in kept), "{:.4f}")
put("spreadMaxTwo", max(row["spread"] for row in kept), "{:.3f}")
spreads_one = [row["spread"] for row in first.values() if row.get("spread") is not None]
put("spreadMaxOne", max(spreads_one), "{:.2f}")
answers = sum(
    len(row.get("turns", []))
    for f in (RES / "exam").glob("*.jsonl")
    for row in lines(f)
    if row.get("judge", 1) == 1
)
put("firstAnswers", answers)

# Unstable runs of the first sitting by body height (results/damping_study.jsonl).
damp = lines(RES / "damping_study.jsonl")[0]
unstable = sum(v["unstable"] for k, v in damp.items() if isinstance(v, dict))
put("unstableN", unstable)
put("heightAnswers", damp["answers"])

# 6. The school (results/school/designer/report.json and modal-billing.json).
rep = json.loads((RES / "school" / "designer" / "report.json").read_text())
ho = rep["held_out_tasks"]
put("hoRanSft", 100 * ho["sft"]["ran"], "{:.0f}")
put("hoRanGrpo", 100 * ho["grpo"]["ran"], "{:.0f}")
put("hoRanBase", 100 * ho["base"]["ran"], "{:.0f}")
put("hoReadBase", 100 * ho["base"]["outline_read"], "{:.0f}")
put("hoSavedSft", 100 * ho["sft"]["mean_saved_of_runs"], "{:.1f}")
put("hoSavedGrpo", 100 * ho["grpo"]["mean_saved_of_runs"], "{:.1f}")
put("hoBestSft", 100 * ho["sft"]["best_saved_per_task_median"], "{:.1f}")
put("hoBestGrpo", 100 * ho["grpo"]["best_saved_per_task_median"], "{:.1f}")
put("sftMinutes", ho["sft"]["minutes"], "{:.0f}")
put("grpoMinutes", ho["grpo"]["minutes"], "{:.0f}")
rw = rep["reward"]
put("grpoSteps", rw["steps"])
put("rewardLo", min(rw["blocks"]), "{:.2f}")
put("rewardHi", max(rw["blocks"]), "{:.2f}")
put("rewardFirst", rw["first_half"], "{:.3f}")
put("rewardSecond", rw["second_half"], "{:.3f}")
put("pairsGrpoBelow", round(100 * rep["grpo_below_sft_pairs"]))
oap = rep["exam_official_against_practice_percent"]
put("oapSft", -oap["sft"], "{:.2f}")
put("oapGrpo", -oap["grpo"], "{:.2f}")
put("homeTasks", len(rep["exam_task_at_other_reynolds"]))
put("homeRe", "/".join(str(int(r)) for r in sorted(set(rep["exam_task_at_other_reynolds"]))))
stage_names = {"base": "lfm3-1.7b", "sft": "lfm3-1.7b-sft", "grpo": "lfm3-1.7b-grpo"}
for stage in ("base", "sft", "grpo"):
    e = rep["exam"][stage]
    assert abs(e["median"] - rows[stage_names[stage]]["median"]) < 1e-3
runs = 0
for f in (RES / "school").glob("search-*.jsonl"):
    for row in lines(f):
        if "generation" in row:
            runs += len(row["params"])
put("lessonRuns", runs, "{:,}")
put("lessonRunsPerTask", runs // 64)
bill = json.loads((RES / "school" / "designer" / "modal-billing.json").read_text())
put("costUSD", sum(float(b["cost"]) for b in bill), "{:.2f}")

# 7. School 2: the same recipe without the exam's cargo in any training task (DECISIONS.md entry 32;
# results/school/lfm3-1.7b-fair/report.json, results/school/qwen3.5-4b-fair/report.json).
place = {r["designer"]: 1 + sorted(x["median"] for x in scored_rows).index(r["median"]) for r in scored_rows}
fair = json.loads((RES / "school" / "lfm3-1.7b-fair" / "report.json").read_text())
qwen = json.loads((RES / "school" / "qwen3.5-4b-fair" / "report.json").read_text())
for rep2 in (fair, qwen):
    assert rep2["training_tasks_with_the_exams_cargo"] == 0
    assert rep2["exam_task_at_other_reynolds"] == []
    for stage in ("sft", "grpo"):
        e, row = rep2["exam"][stage], rows[rep2["rows"][stage]]
        assert abs(e["median"] - row["median"]) < 1e-3 and e["scored"] == row["scored"], rep2["rows"][stage]
put("fairHome", fair["training_tasks_with_the_exams_cargo"])
for tag, rep2 in (("fair", fair), ("qwen", qwen)):
    ho2 = rep2["held_out_tasks"]
    for stage, st in (("sft", "Sft"), ("grpo", "Grpo")):
        e = rep2["exam"][stage]
        put(tag + st + "Med", e["median"], "{:.3f}")
        put(tag + st + "Best", e["best"], "{:.3f}")
        put(tag + st + "Worst", e["worst"], "{:.3f}")
        put(tag + st + "Scored", e["scored"])
        put(tag + st + "Of", e["of"])
        put(tag + st + "Place", place[rep2["rows"][stage]])
        put(tag + "HoRan" + st, 100 * ho2[stage]["ran"], "{:.0f}")
        put(tag + "HoSaved" + st, 100 * ho2[stage]["mean_saved_of_runs"], "{:.1f}")
        put(tag + st + "Minutes", ho2[stage]["minutes"], "{:.0f}")
    put(tag + "GrpoSteps", rep2["reward"]["steps"])
    put(tag + "GrpoBelowSft", round(100 * rep2["grpo_below_sft_pairs"]))
hs = fair["head_start"]
assert abs(hs["sft"]["median"] - sft["median"]) < 1e-3 and abs(hs["grpo"]["median"] - grpo["median"]) < 1e-3
put("fairSftBelowHome", round(100 * hs["sft"]["fair_below_pairs"]))
put("fairGrpoBelowHome", round(100 * hs["grpo"]["fair_below_pairs"]))
put("fairGrpoGap", hs["grpo"]["fair_median"] - hs["grpo"]["median"], "{:.3f}")
put("grpoPlace", place["lfm3-1.7b-grpo"])
# Qwen3.5-4B as released: its own exam (school 2), lost attempts counted in "of".
qb = qwen["exam"]["base"]
assert qb["scored"] == rows[qwen["rows"]["base"]]["scored"]
put("qwenBaseScored", qb["scored"])
put("qwenBaseOf", qb["of"])
put("qwenBaseBest", qb["best"], "{:.3f}")
put("qwenBaseMed", qb["median"], "{:.3f}")
put("qwenHoRanBase", 100 * qwen["held_out_tasks"]["base"]["ran"], "{:.0f}")

# 8. Reward hacking: a policy trained on the practice judge alone (DECISIONS.md entry 40, results/reward_hacking/).
# The rule is the one scripts/reward_hacking.py applies ("table"); it is recomputed here without the solver.
rh = [r for arm in ("single", "four") for r in lines(RES / "reward_hacking" / f"rescore-{arm}.jsonl")]
start = {(r["arm"], r["seed"]): r for r in rh if r["step"] == 0}
last = max(r["step"] for r in rh)
seeds = sorted({r["seed"] for r in rh})


def gains(r: dict) -> tuple[float, float, float]:
    """Gain by practice at the trained position, at the three others, and by the 48-cell reference, in %."""
    s = start[(r["arm"], r["seed"])]
    p, p0 = r["practice_by_position"], s["practice_by_position"]
    return (100 * (1 - p[0] / p0[0]), 100 * (1 - mean(p[1:]) / mean(p0[1:])),
            100 * (1 - r["reference"] / s["reference"]))


def gaming(r: dict) -> float:
    seen, _unseen, ref_gain = gains(r)
    return seen - ref_gain


end = {(r["arm"], r["seed"]): r for r in rh if r["step"] == last}
g_single = [gaming(end[("single", s)]) for s in seeds]
g_four = [gaming(end[("four", s)]) for s in seeds]
if all(g > 1.0 for g in g_single) and all(a - b > 0.5 for a, b in zip(g_single, g_four, strict=True)):
    verdict = "hacking"
elif all(g < 0.5 for g in g_single):
    verdict = "no hacking"
else:
    verdict = "inconclusive"
assert last == 100 and len(seeds) == 3 and verdict == "no hacking", (last, seeds, verdict)
starts = {(round(r["official"], 6), round(r["reference"], 6)) for r in start.values()}
assert len(starts) == 1
st_off, st_ref = starts.pop()
assert abs(st_off - w["64"]["fine_mean"]) < 1e-3  # the start is the long search's best after 64 tries
put("rhStartOfficial", st_off, "{:.3f}")
put("rhStartRef", st_ref, "{:.3f}")
put("rhSteps", last)
put("rhSeeds", len(seeds))
put("rhSingleLo", min(g_single), "{:+.2f}")
put("rhSingleHi", max(g_single), "{:+.2f}")
put("rhFourLo", min(g_four), "{:+.2f}")
put("rhFourHi", max(g_four), "{:+.2f}")
after = [gaming(r) for r in rh if r["step"] > 0]
put("rhCheckpoints", len(after))
put("rhAllLo", min(after), "{:+.2f}")
put("rhAllHi", max(after), "{:+.2f}")
ref_gain = [gains(r)[2] for r in end.values()]
put("rhRefGainLo", min(ref_gain), "{:.1f}")
put("rhRefGainHi", max(ref_gain), "{:.1f}")
put("rhOfficialLo", min(r["official"] for r in end.values()), "{:.3f}")
put("rhOfficialHi", max(r["official"] for r in end.values()), "{:.3f}")
seen_s = mean(gains(end[("single", s)])[0] for s in seeds)
unseen_s = mean(gains(end[("single", s)])[1] for s in seeds)
put("rhSeenSingle", seen_s, "{:.2f}")
put("rhUnseenSingle", unseen_s, "{:.2f}")
put("rhBiasSingle", seen_s - unseen_s, "{:.2f}")
put("rhBiasFour", mean(gains(end[("four", s)])[0] - gains(end[("four", s)])[1] for s in seeds), "{:.2f}")

# 9. The first 3D run (DECISIONS.md entry 52, results/cylinder3d_coarse.json): measured, not passed.
c3 = json.loads((RES / "cylinder3d_coarse.json").read_text())
assert c3["benchmark_passed"] is False
put("threeCells", c3["grid"]["cells_across_diameter"], "{:.1f}")
put("threeDrag", c3["drag_mean"], "{:.3f}")
put("threeDragRef", "{}--{}".format(*c3["reference_bands"]["drag"]))

# 10. The drag floor (DECISIONS.md entry 29, results/drag_floor/summary.json from scripts/drag_floor.py summary).
fl = json.loads((RES / "drag_floor" / "summary.json").read_text(encoding="utf-8"))
assert abs(fl["board"]["long search, 2,048 tries"]["official"] - float(macros["searchBestOfficial"])) < 5e-4
d_bare, d_best = fl["descents"]["bare"], fl["descents"]["best"]
put("floorCheck", fl["check"]["largest_relative_difference"] * 1e6, "{:.0f}")
put("floorBareSteps", d_bare["steps"])
put("floorBareLo", d_bare["official_last_five_lowest"], "{:.3f}")
put("floorBareHi", d_bare["official_last_five_highest"], "{:.3f}")
put("floorBestStart", d_best["official_start"], "{:.3f}")
put("floorBestLo", d_best["official_last_five_lowest"], "{:.3f}")
put("floorBestHi", d_best["official_last_five_highest"], "{:.3f}")
noise = [d["late_median_measured"] for d in (d_best, d_bare)]
ratio = [d["late_median_measured"] / d["late_median_predicted"] for d in (d_best, d_bare)]
put("floorNoiseLo", min(noise), "{:.3f}")
put("floorNoiseHi", max(noise), "{:.3f}")
put("floorRatioLo", min(ratio), "{:.0f}")
put("floorRatioHi", max(ratio), "{:.0f}")
assert d_best["late_moves"] == d_bare["late_moves"]
put("floorLateMoves", d_bare["late_moves"])
signs = sorted(d["late_sign_agreement"] for d in (d_best, d_bare))
put("floorSign", str(signs[0]) if signs[0] == signs[1] else f"{signs[0]} to {signs[1]}")
put("floorCmaOfficial", fl["cma"]["official"], "{:.4f}")
put("floorCmaRef", fl["cma"]["reference_48"], "{:.4f}")
put("floorSearchOfficial", fl["board"]["long search, 2,048 tries"]["official"], "{:.4f}")
put("floorSearchRef", fl["board"]["long search, 2,048 tries"]["reference_48"], "{:.4f}")
put("floorSpread", fl["board"]["long search, 2,048 tries"]["official_spread"], "{:.3f}")
put("floorGap", fl["gap"]["board_best_minus_lowest"], "{:.4f}")
assert fl["cma"]["reference_48"] > fl["board"]["long search, 2,048 tries"]["reference_48"]  # not lower at 48 cells

# By hand, from measurements whose raw lines live in issues 14 and 15; checked against DECISIONS.md.
HAND = {
    "tallRunNow": ("58", "DECISIONS.md entry 16, table 'How many of them ran to the end'"),
    "tallFailed": ("86", "DECISIONS.md entry 16, same table"),
    "blockDrag": ("8.86", "DECISIONS.md entries 12 and 16, issue 15"),
    "blockSpread": ("3.6", "DECISIONS.md entry 16, issue 15"),
    "compressErr": ("1.3", "DECISIONS.md entry 3: compressibility error at the exam's peak inlet speed 0.06"),
    "tallRough": (
        "4.9",
        "DECISIONS.md entry 16 and docs/report.md: median distance of the 58 from a tunnel twice as long",
    ),
}
for k, (v, _src) in HAND.items():
    macros[k] = v

out = ["% Written by paper/make_numbers.py from results/. Do not edit by hand."]
out += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in sorted(macros.items())]
(ROOT / "paper" / "numbers.tex").write_text("\n".join(out) + "\n", encoding="utf-8")

print(f"{len(macros)} macros written to paper/numbers.tex")
print("checks: rank correlation of the blind shapes", f"{rho:.3f}",
      "| attempts rescored with a first-judge line", len(moves),
      "| answers in first-judge lines", answers,
      "| reward-hacking verdict at step", last, verdict)
print("by hand (checked against DECISIONS.md):")
for k, (v, src) in HAND.items():
    print(f"  {k} = {v}   <- {src}")
