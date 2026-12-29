"""Tests of our code on made-up files, against an independent computation written here (plain pandas and scipy).

    python3 test/test_all.py [<code folder>] [<checks file>]

Makes fresh made-up files with two seeds, runs code/run_all.py on each, and compares every output with the independent
computation and with the generator's own truth. Exits 1 if any check fails. No printed number of the paper is used here
(those step checks are in test/printed_checks.py).
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "code")
CHECKS = sys.argv[2] if len(sys.argv) > 2 else None
results = []


def check(name, ours, indep, tol=1e-9):
    if isinstance(ours, str) or isinstance(indep, str):
        ok = ours == indep
    else:
        ok = (np.isnan(ours) and np.isnan(indep)) or abs(float(ours) - float(indep)) <= tol
    results.append((name, ours, indep, "passed" if ok else "FAILED"))


def independent(fake, s):
    sv = pd.read_csv(os.path.join(fake, "surveys.csv"), dtype=str, keep_default_na=False)
    truth = pd.read_csv(os.path.join(fake, "truth.csv"))
    sv["rowid"] = np.arange(len(sv))
    # duplicates: first submission of a participant for a problem
    sv["ts"] = pd.to_datetime(sv["Submitted_At"], format="%m/%d/%Y %H:%M")
    first = sv.sort_values(["ts", "rowid"]).groupby(["Participant_ID", "Problem_ID"]).head(1)
    kept = first[first["Solved"] != "No"].copy()
    kept["t"] = kept["Total_Time_Spent"].astype(float)
    kept = kept.merge(truth[["_rowid", "_arm"]], left_on="rowid", right_on="_rowid")
    out = {"rows_kept": len(kept), "dups": len(sv) - len(first), "uns": int((first["Solved"] == "No").sum())}
    mc = kept.loc[kept._arm == "Control", "t"].mean()
    mk = kept.loc[kept._arm == "Copilot", "t"].mean()
    out.update(mc=mc, mk=mk, pct=100 * (mc - mk) / mc, n_control=int((kept._arm == "Control").sum()))
    # paired test: participant means
    pm = kept.pivot_table(index="Participant_ID", columns="_arm", values="t", aggfunc="mean").dropna()
    diff = (pm["Copilot"] - pm["Control"]).to_numpy()
    out["time_pairs"] = len(diff)
    nz = diff[diff != 0]
    res = stats.wilcoxon(nz, alternative="less", zero_method="wilcox", correction=True,
                         method="approx" if len(np.unique(np.abs(nz))) < len(nz) else "exact")
    out["time_W"], out["time_p"] = float(res.statistic), float(res.pvalue)
    # quality, joined on participant and problem
    q = pd.read_csv(os.path.join(fake, "quality.csv"), dtype={"Participant_ID": str, "Problem_ID": str})
    kq = kept.merge(q, on=["Participant_ID", "Problem_ID"], how="left")
    for col, alt in [("Unit_Test_Success_Ratio", "greater"), ("Bugs", "less"), ("Code_Smells", "less")]:
        pm = kq.dropna(subset=[col]).pivot_table(index="Participant_ID", columns="_arm", values=col, aggfunc="mean").dropna()
        dd = (pm["Copilot"] - pm["Control"]).to_numpy()
        nz = dd[dd != 0]
        ties = len(np.unique(np.abs(nz))) < len(nz) or len(nz) < len(dd)
        r = stats.wilcoxon(nz, alternative=alt, zero_method="wilcox", correction=True, method="approx" if ties else "exact")
        out[col + "_W"], out[col + "_p"], out[col + "_pairs"] = float(r.statistic), float(r.pvalue), len(dd)
    u = kq.groupby("_arm")["Unit_Test_Success_Ratio"].mean()
    out["ut_rel"] = 100 * (u["Copilot"] - u["Control"]) / u["Control"]
    # Table 3 with merged proficiency
    kept["pp"] = kept["Python_Proficiency"].replace({"Novice": "Beginner", "Expert": "Advanced"})
    for lev in ["Beginner", "Intermediate", "Advanced"]:
        g = kept[kept.pp == lev].groupby("_arm")["t"].mean()
        out["t3_" + lev] = 100 * (g["Control"] - g["Copilot"]) / g["Control"]
    out["kept_ids"] = sorted(kept["rowid"].tolist())
    out["kept_arm"] = kept.sort_values("rowid")["_arm"].tolist()
    return out


def run_one(seed):
    tmp = tempfile.mkdtemp(prefix="t1597-")
    fake, outd = os.path.join(tmp, "in"), os.path.join(tmp, "out")
    subprocess.run([sys.executable, os.path.join(HERE, "make_fake.py"), fake, str(seed)], check=True, capture_output=True)
    r = subprocess.run([sys.executable, os.path.join(CODE, "run_all.py"), fake, outd], capture_output=True, text=True)
    if r.returncode != 0:
        results.append((f"seed {seed}: run_all ran", r.stderr.strip().splitlines()[-1:] or "", "exit 0", "FAILED"))
        return
    s = json.load(open(os.path.join(CODE, "settings.json")))
    ind = independent(fake, s)
    main = dict(l.rstrip("\n").split("\t", 1) for l in open(os.path.join(outd, "main.txt")) if "\t" in l)
    t2 = pd.read_csv(os.path.join(outd, "table2.tsv"), sep="\t").set_index("Metric")
    t3 = pd.read_csv(os.path.join(outd, "table3.tsv"), sep="\t").set_index("Python_Proficiency")
    kept = pd.read_csv(os.path.join(outd, "kept_rows.csv"))
    P = f"seed {seed}: "
    check(P + "duplicates removed", int(main["duplicates_removed"]), ind["dups"], 0)
    check(P + "unsolved removed", int(main["unsolved_removed"]), ind["uns"], 0)
    check(P + "rows kept", int(main["rows_kept"]), ind["rows_kept"], 0)
    check(P + "Control rows kept", int(main["kept_Control"]), ind["n_control"], 0)
    same = len(kept) == len(ind["kept_arm"]) and all(a == b for a, b in zip(kept["Arm"], ind["kept_arm"]))
    check(P + "arm of every kept row = generator's arm (rows that differ)",
          sum(a != b for a, b in zip(kept["Arm"], ind["kept_arm"])) + abs(len(kept) - len(ind["kept_arm"])), 0, 0)
    check(P + "mean time Control", float(main["mean_Total_Time_Spent_Control"]), ind["mc"], 1e-4)
    check(P + "mean time Copilot", float(main["mean_Total_Time_Spent_Copilot"]), ind["mk"], 1e-4)
    check(P + "improvement percent", float(main["Overall_Productivity_Improvement_pct"]), ind["pct"], 1e-4)
    check(P + "time pairs", t2.loc["Total_Time_Spent", "pairs"], ind["time_pairs"], 0)
    check(P + "time W", t2.loc["Total_Time_Spent", "W"], ind["time_W"], 1e-6)
    check(P + "time p", t2.loc["Total_Time_Spent", "p_value"], ind["time_p"], 1e-6)
    for col in ["Unit_Test_Success_Ratio", "Bugs", "Code_Smells"]:
        check(P + col + " pairs", t2.loc[col, "pairs"], ind[col + "_pairs"], 0)
        check(P + col + " W", t2.loc[col, "W"], ind[col + "_W"], 1e-6)
        check(P + col + " p", t2.loc[col, "p_value"], ind[col + "_p"], 1e-6)
    check(P + "unit test difference, relative", float(main["Unit_test_success_difference_pct (relative)"]), ind["ut_rel"], 1e-4)
    for lev in ["Beginner", "Intermediate", "Advanced"]:
        check(P + "Table 3 " + lev, t3.loc[lev, "Improvement_pct"], ind["t3_" + lev], 1e-3)
    # the generator makes Copilot faster: the sign must come out right
    check(P + "direction: Copilot faster (generator truth)", str(float(main["Overall_Productivity_Improvement_pct"]) > 0), "True")


def exact_check():
    """Our exact signed-rank distribution against scipy's, on untied differences."""
    sys.path.insert(0, CODE)
    import chain
    rng = np.random.default_rng(7)
    for n in (8, 17, 22):
        d = rng.normal(-0.5, 1, n)
        d = d[d != 0]
        for alt in ("less", "greater"):
            o = chain.signed_rank(d, alt, "wilcox", "exact")
            r = stats.wilcoxon(d, alternative=alt, method="exact")
            check(f"exact p, n {n}, {alt}", o[3], float(r.pvalue), 1e-12)
            check(f"exact W, n {n}, {alt}", o[2], float(r.statistic), 0)


if __name__ == "__main__":
    for seed in (1597, 2024):
        run_one(seed)
    exact_check()
    lines = [f"{st}\t{n}\tours={o}\tindependent={i}" for n, o, i, st in results]
    text = "\n".join(lines) + f"\n{sum(r[3] == 'passed' for r in results)} passed, {sum(r[3] != 'passed' for r in results)} failed\n"
    if CHECKS:
        open(CHECKS, "w").write(text)
    print(text)
    sys.exit(0 if all(r[3] == "passed" for r in results) else 1)
