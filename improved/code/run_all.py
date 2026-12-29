"""One command runs the whole chain:
    python3 code/run_all.py <inputs folder> [<out folder>] [<settings.json>]
The inputs folder holds surveys.csv, assignment.csv (needed when arm_source is "design") and quality.csv (optional).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402

PLACES = {
    "duplicate_keep": "Section 4.7: 6 duplicates removed; which copy stays is not said",
    "unsolved_source": "Section 4.7 (22 unsolved removed) and 4.4 (grading of correctness)",
    "clean_order": "Section 4.7, order of the text",
    "arm_source": "Section 3, A/B Testing (page 4): random halves, reversed in week 4",
    "week3_control_half": "Section 3 (page 4): not printed; labels only",
    "percent_unit": "Formula box (page 11) and Table 1 means over data points",
    "pair_unit": "Section 4.8: same set of users in both groups; pairing not described",
    "pair_summary": "Section 4.8: not described; the paper's statistic is the mean",
    "zero_method": "Table 2: not described; software not named",
    "p_method": "Table 2: not described; software not named",
    "quality_rows": "Section 4.7: the 172 points used for all the statistical analysis",
    "min_nonzero_for_test": "Table 2, Vulnerabilities: 1 non-zero point, not tested; cut-off ours",
    "proficiency_merge": "Section 4.9.1, below Table 3 (page 10): stated",
    "unit_test_diff": "Section 4.9.2 (page 12): '12.86% more success ratio', relative or points",
}
# Choices fixed in the code, not switches (added at the second check, 29 December 2026).
FIXED = [
    ("unsolved_values", "settings.json list", "Section 4.7: answers of the Solved column read as 'could not solve'; ours"),
    ("blank_time_rows", "dropped and counted in main.txt", "Section 4.7 reports none; ours"),
    ("outliers", "kept", "Section 4.7, Figure 1 (page 8): 'not excluded from the dataset'; stated"),
    ("pair_difference", "Copilot minus Control", "Table 2 hypotheses (pages 9 and 10); sign ours"),
    ("W", "sum of the ranks of positive differences (V of R's wilcox.test)", "Table 2: not described; ours"),
    ("sample_size", "both pairs and pairs_nonzero are written", "Table 2 'Sample size': which count is not described"),
    ("Submitted_At", "read by pandas, month first; unreadable dates sort last", "Section 4.7: not described; ours"),
]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    inp = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(HERE), "out")
    sfile = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "settings.json")
    s = json.load(open(sfile))
    paths = {k: os.path.join(inp, k + ".csv") for k in ("surveys", "assignment", "quality")}
    for k in ("surveys",) + (("assignment",) if s["arm_source"] == "design" else ()):
        if not os.path.exists(paths[k]):
            sys.exit(f"STOP: input missing: {paths[k]}")
    if not os.path.exists(paths["quality"]):
        paths["quality"] = None
    os.makedirs(out, exist_ok=True)

    log = {}
    sv, asg, q = chain.load(paths, s)
    d = chain.clean(sv, s, log)
    d = chain.assign_arm(d, asg, s)
    log["kept_Control"] = int((d["Arm"] == "Control").sum())
    log["kept_Copilot"] = int((d["Arm"] == "Copilot").sum())
    t1 = chain.table1(d)
    c, k, pct = chain.improvement(d, s)
    t2 = chain.table2(d, q, s, log)
    t3 = chain.table3(d, s) if "Python_Proficiency" in d.columns else None
    ut = chain.unit_test_difference(d, q, s)

    t1.to_csv(os.path.join(out, "table1.tsv"), sep="\t", index=False, float_format="%.4f")
    t2.to_csv(os.path.join(out, "table2.tsv"), sep="\t", index=False, float_format="%.6f")
    if t3 is not None:
        t3.to_csv(os.path.join(out, "table3.tsv"), sep="\t", index=False, float_format="%.4f")
    d.drop(columns=["_row"]).to_csv(os.path.join(out, "kept_rows.csv"), index=False)
    with open(os.path.join(out, "main.txt"), "w") as f:
        f.write("Our code, never run on the authors' data.\n")
        f.write(f"inputs: {os.path.basename(os.path.abspath(inp))}\n")
        for kk, vv in log.items():
            f.write(f"{kk}\t{vv}\n")
        f.write(f"mean_Total_Time_Spent_Control\t{c:.4f}\n")
        f.write(f"mean_Total_Time_Spent_Copilot\t{k:.4f}\n")
        f.write(f"Overall_Productivity_Improvement_pct\t{pct:.4f}\n")
        f.write(f"Unit_test_success_difference_pct ({s['unit_test_diff']})\t{ut:.4f}\n")
    with open(os.path.join(out, "choices.tsv"), "w") as f:
        f.write("switch\tvalue\tplace in the paper\n")
        for kk, place in PLACES.items():
            f.write(f"{kk}\t{json.dumps(s[kk])}\t{place}\n")
        for kk, val, place in FIXED:
            f.write(f"{kk} (fixed)\t{val}\t{place}\n")
    print(open(os.path.join(out, "main.txt")).read())
    print(t2.to_string(index=False))


if __name__ == "__main__":
    main()
