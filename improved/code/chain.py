"""The chain of the main output of Chatterjee, Liu, Rowland and Hogarth (2024), written from the paper.

From the per-challenge survey records of the A/B phase (weeks 3 and 4) to:
  - the cleaned data points (section 4.7: duplicates and unsolved problems removed),
  - Table 1 (summary of Total_Time_Spent and counts by group),
  - the overall productivity improvement in percent (formula box, page 11),
  - Table 2 (one-sided Wilcoxon signed rank tests, paired),
  - Table 3 (improvement by Python proficiency) and the unit test difference (page 12).
Every open choice is read from settings.json. Our code, never run on the authors' data.
"""
import math
import numpy as np
import pandas as pd

ARMS = ("Control", "Copilot")
QUALITY = ["Unit_Test_Success_Ratio", "Bugs", "Code_Smells", "Vulnerabilities"]
# Table 2 hypotheses: H1 says Copilot is lower (time, bugs, smells, vulnerabilities) or higher (unit test success).
ALTERNATIVE = {"Total_Time_Spent": "less", "Unit_Test_Success_Ratio": "greater", "Bugs": "less",
               "Code_Smells": "less", "Vulnerabilities": "less"}


class InputError(SystemExit):
    pass


def _read(path, mapping, what):
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    inverse = {theirs: ours for ours, theirs in mapping.items()}
    df = df.rename(columns=inverse)
    return df


def load(paths, s):
    cols = s["columns"]
    sv = _read(paths["surveys"], cols["surveys"], "surveys")
    need = ["Participant_ID", "Week", "Problem_ID", "Total_Time_Spent"]
    if s["duplicate_keep"] in ("first", "last"):
        need.append("Submitted_At")
    need.append("Solved" if s["unsolved_source"] == "survey" else "Graded_Correct")
    if s["arm_source"] == "column":
        need.append("Group")
    miss = [c for c in need if c not in sv.columns]
    if miss:
        raise InputError(f"surveys file lacks columns {miss}; map them in settings.json 'columns'")
    asg = None
    if s["arm_source"] == "design":
        asg = _read(paths["assignment"], cols["assignment"], "assignment")
        if not {"Participant_ID", "Half"} <= set(asg.columns):
            raise InputError("assignment file needs Participant_ID and Half")
    q = None
    if paths.get("quality"):
        q = _read(paths["quality"], cols["quality"], "quality")
        if not {"Participant_ID", "Problem_ID"} <= set(q.columns):
            raise InputError("quality file needs Participant_ID and Problem_ID")
    return sv, asg, q


def clean(sv, s, log):
    """Section 4.7. Returns kept rows; every removal is counted in log."""
    d = sv.copy()
    d["_row"] = np.arange(len(d))
    log["rows_read"] = len(d)

    def drop_dups(x):
        if "Submitted_At" in x.columns:
            x = x.assign(_t=pd.to_datetime(x["Submitted_At"], errors="coerce")).sort_values(["_t", "_row"], kind="stable")
        before = len(x)
        x = x.drop_duplicates(["Participant_ID", "Problem_ID"], keep=s["duplicate_keep"])
        log["duplicates_removed"] = before - len(x)
        return x

    def drop_unsolved(x):
        col = "Solved" if s["unsolved_source"] == "survey" else "Graded_Correct"
        bad = x[col].astype(str).str.strip().isin(s["unsolved_values"])
        log["unsolved_removed"] = int(bad.sum())
        return x[~bad]

    if s["clean_order"] == "duplicates_then_unsolved":
        d = drop_unsolved(drop_dups(d))
    else:
        d = drop_dups(drop_unsolved(d))
    d = d.assign(Total_Time_Spent=pd.to_numeric(d["Total_Time_Spent"].str.strip(), errors="coerce"))
    blank = d["Total_Time_Spent"].isna()
    log["kept_rows_blank_time_removed"] = int(blank.sum())  # reported, never silent; the paper reports none
    d = d[~blank]
    d = d.assign(Week=pd.to_numeric(d["Week"], errors="coerce").astype("Int64"))
    log["rows_kept"] = len(d)
    return d.sort_values("_row").drop(columns=[c for c in ("_t",) if c in d.columns])


def assign_arm(d, asg, s):
    """Page 4: random halves; the half that is Control in week 3 is Copilot in week 4."""
    if s["arm_source"] == "column":
        return d.assign(Arm=d["Group"].str.strip())
    m = d.merge(asg[["Participant_ID", "Half"]], on="Participant_ID", how="left", validate="many_to_one")
    if m["Half"].eq("").any() or m["Half"].isna().any():
        bad = sorted(m.loc[m["Half"].isna() | m["Half"].eq(""), "Participant_ID"].unique())
        raise InputError(f"participants without a half in the assignment file: {bad[:10]}")
    ctl3 = m["Half"].str.strip() == s["week3_control_half"]
    wk3 = m["Week"] == 3
    if not m["Week"].isin([3, 4]).all():
        raise InputError("Week must be 3 or 4")
    control = (ctl3 & wk3) | (~ctl3 & ~wk3)
    return m.assign(Arm=np.where(control, "Control", "Copilot"))


def table1(d):
    out = []
    t = d.groupby("Arm")["Total_Time_Spent"]
    for name, f in [("N", "count"), ("Min.", "min"), ("1st Quartile", lambda x: x.quantile(0.25)),
                    ("Median", "median"), ("Mean", "mean"), ("3rd Quartile", lambda x: x.quantile(0.75)), ("Max.", "max")]:
        r = t.agg(f)
        out.append(("Total_Time_Spent", name, r.get("Control", np.nan), r.get("Copilot", np.nan)))
    for col in ("Python_Proficiency", "Debugging_Time_Ratio", "Difficulty_Level"):
        if col in d.columns:
            ct = pd.crosstab(d[col], d["Arm"])
            for lev in ct.index:
                out.append((col, lev, ct.loc[lev].get("Control", 0), ct.loc[lev].get("Copilot", 0)))
    return pd.DataFrame(out, columns=["variable", "row", "Control", "Copilot"])


def improvement(d, s, col="Total_Time_Spent"):
    """Formula box, page 11: (mean Control - mean Copilot) / mean Control * 100."""
    if s["percent_unit"] == "participant":
        d = d.groupby(["Participant_ID", "Arm"], as_index=False)[col].mean()
    m = d.groupby("Arm")[col].mean()
    return m["Control"], m["Copilot"], (m["Control"] - m["Copilot"]) / m["Control"] * 100


def table3(d, s):
    p = d["Python_Proficiency"].replace(s["proficiency_merge"])
    rows = []
    for lev in ["Beginner", "Intermediate", "Advanced"]:
        x = d[p == lev]
        if x["Arm"].nunique() < 2:
            rows.append((lev, np.nan, np.nan, np.nan))
            continue
        c, k, pct = improvement(x, {"percent_unit": "data_point"})
        rows.append((lev, c, k, pct))
    return pd.DataFrame(rows, columns=["Python_Proficiency", "Mean_Control", "Mean_Copilot", "Improvement_pct"])


# ---------- Wilcoxon signed rank, one sided (software not named in the paper; R conventions by default) ----------

def _exact_counts(n):
    """Number of subsets of {1..n} for each rank sum."""
    top = n * (n + 1) // 2
    c = np.zeros(top + 1, dtype=object)
    c[0] = 1
    for k in range(1, n + 1):
        c[k:] = c[k:] + c[:-k].copy()
    return c


def _norm_cdf(z):
    return 0.5 * math.erfc(-z / math.sqrt(2))


def signed_rank(diff, alternative, zero_method="wilcox", p_method="auto"):
    """diff = Copilot minus Control, one value per pair. Returns n_pairs, n_used, W (sum of positive ranks), p, method."""
    diff = np.asarray(diff, dtype=float)
    n_pairs = len(diff)
    if zero_method == "wilcox":
        d = diff[diff != 0]
        r = pd.Series(np.abs(d)).rank(method="average").to_numpy()
        n0 = 0
    elif zero_method == "pratt":
        rall = pd.Series(np.abs(diff)).rank(method="average").to_numpy()
        keep = diff != 0
        d, r = diff[keep], rall[keep]
        n0 = int((~keep).sum())
    else:
        raise InputError("zero_method must be wilcox or pratt")
    n = len(d)
    if n == 0:
        return n_pairs, 0, np.nan, np.nan, "no non-zero pairs"
    w = float(r[d > 0].sum())
    ties = pd.Series(np.abs(d)).value_counts()
    has_ties = bool((ties > 1).any())
    method = p_method
    if p_method == "auto":
        method = "exact" if (n < 50 and not has_ties and n0 == 0 and len(d) == n_pairs) else "normal"
    if method == "exact":
        if r.astype(float).round().tolist() != r.tolist() or has_ties:
            raise InputError("exact p needs untied integer ranks; use p_method normal")
        c = _exact_counts(n)
        total = 2 ** n
        wi = int(round(w))
        p = sum(c[: wi + 1]) / total if alternative == "less" else sum(c[wi:]) / total
        return n_pairs, n, w, float(p), "exact"
    mean = n * (n + 1) / 4
    var = n * (n + 1) * (2 * n + 1) / 24
    if zero_method == "pratt" and n0:
        mean -= n0 * (n0 + 1) / 4
        var -= n0 * (n0 + 1) * (2 * n0 + 1) / 24
    var -= float(((ties ** 3) - ties).sum()) / 48
    z = w - mean
    z = (z + 0.5) / math.sqrt(var) if alternative == "less" else (z - 0.5) / math.sqrt(var)
    p = _norm_cdf(z) if alternative == "less" else 1 - _norm_cdf(z)
    return n_pairs, n, w, p, "normal, tie and continuity corrected"


def pairs(d, col, s):
    """One pair per unit: the summary of the unit's kept values in each arm; units with values in both arms."""
    unit = "Participant_ID" if s["pair_unit"] == "participant" else "Problem_ID"
    x = d.dropna(subset=[col])
    g = x.groupby([unit, "Arm"])[col].agg(s["pair_summary"]).unstack("Arm")
    g = g.dropna(subset=[a for a in ARMS if a in g.columns])
    if not set(ARMS) <= set(g.columns):
        return pd.Series(dtype=float)
    return (g["Copilot"] - g["Control"])


def table2(d, q, s, log):
    rows = []
    tests = [("Productivity", "Total_Time_Spent", d)]
    if q is not None:
        base = d if s["quality_rows"] == "cleaned" else None
        if base is None:
            raise InputError("quality_rows 'all' needs the uncleaned rows; not built")
        qq = q.copy()
        for c in QUALITY:
            if c in qq.columns:
                qq[c] = pd.to_numeric(qq[c].str.strip(), errors="coerce")
        m = base.merge(qq, on=["Participant_ID", "Problem_ID"], how="left", validate="one_to_one")
        log["quality_rows_matched"] = int(m[[c for c in QUALITY if c in m.columns]].notna().any(axis=1).sum())
        for c in QUALITY:
            if c in m.columns:
                cat = "Code Security" if c == "Vulnerabilities" else "Code Quality"
                tests.append((cat, c, m))
    for cat, col, data in tests:
        nonzero = int((data[col].dropna() != 0).sum())
        if col != "Total_Time_Spent" and col != "Unit_Test_Success_Ratio" and nonzero < s["min_nonzero_for_test"]:
            rows.append((cat, col, ALTERNATIVE[col], np.nan, np.nan, np.nan, np.nan,
                         f"not tested: {nonzero} non-zero data points", ""))
            continue
        diff = pairs(data, col, s)
        n_pairs, n_used, w, p, how = signed_rank(diff.to_numpy(), ALTERNATIVE[col], s["zero_method"], s["p_method"])
        dec = "H0 rejected" if p < s["alpha"] else "H0 not rejected"
        rows.append((cat, col, ALTERNATIVE[col], n_pairs, n_used, w, p, dec, how))
    return pd.DataFrame(rows, columns=["Category", "Metric", "H1_Copilot_is", "pairs", "pairs_nonzero", "W", "p_value",
                                       "Decision", "p_method"])


def unit_test_difference(d, q, s):
    if q is None or "Unit_Test_Success_Ratio" not in q.columns:
        return np.nan
    qq = q.assign(Unit_Test_Success_Ratio=pd.to_numeric(q["Unit_Test_Success_Ratio"].str.strip(), errors="coerce"))
    m = d.merge(qq[["Participant_ID", "Problem_ID", "Unit_Test_Success_Ratio"]], on=["Participant_ID", "Problem_ID"],
                how="left", validate="one_to_one")
    mm = m.groupby("Arm")["Unit_Test_Success_Ratio"].mean()
    if s["unit_test_diff"] == "relative":
        return (mm["Copilot"] - mm["Control"]) / mm["Control"] * 100
    return (mm["Copilot"] - mm["Control"]) * 100
