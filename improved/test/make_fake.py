"""Made-up files shaped like the records the paper describes (sections 3, 4.2, 4.6, 4.7). Never the authors' data.

    python3 test/make_fake.py <out folder> [seed]

Writes surveys.csv (200 survey rows), assignment.csv (random halves), quality.csv (unit tests and SonarQube per solution)
and, apart from the inputs, truth.csv (the generator's own arm and flags of each survey row) for the tests.
Shares of proficiency and difficulty are round numbers of ours. The time effect of the generator (EFFECT) is ours.
No printed result of the paper (means, percents, W, p) is used here.
"""
import os
import sys
import numpy as np
import pandas as pd

N_ROWS, N_DUP, N_UNSOLVED = 200, 6, 22      # sizes of the input file as the paper describes it (4.6, 4.7)
N_PART, N_BOTH = 110, 26                    # "over 100 participants"; ours: how many answer in both weeks
EFFECT = 0.65                               # ours: Copilot time = 0.65 x Control time, on average in logs
PROF = {"Beginner": .10, "Novice": .05, "Intermediate": .50, "Advanced": .25, "Expert": .10}
DIFF = {"Very Easy": .15, "Easy": .60, "Medium": .18, "Hard": .07}
DEBUG = ["0-20%", "21-40%", "41-60%", "61-80%", "81-100%"]


def main(out, seed=1597):
    rng = np.random.default_rng(seed)
    os.makedirs(out, exist_ok=True)
    pid = [f"P{n:03d}" for n in rng.choice(np.arange(100, 999), N_PART, replace=False)]
    half = rng.permutation(["A"] * (N_PART // 2) + ["B"] * (N_PART - N_PART // 2))
    prof = rng.choice(list(PROF), N_PART, p=list(PROF.values()))
    ability = rng.normal(0, 0.45, N_PART)
    prob_diff = {p: rng.choice(list(DIFF), p=list(DIFF.values())) for p in range(1, 13)}
    # problems answered: N_BOTH participants in both weeks, the others in one week; rows until 194 unique
    target = N_ROWS - N_DUP
    plan = []
    for i in range(N_PART):
        weeks = [3, 4] if i < N_BOTH else [int(rng.choice([3, 4]))]
        for w in weeks:
            k = 1 + rng.poisson(0.3)
            probs = rng.choice(np.arange(1, 7) + (0 if w == 3 else 6), min(k, 6), replace=False)
            plan += [(i, w, int(p)) for p in probs]
    plan = plan[:target] if len(plan) >= target else plan
    while len(plan) < target:  # top up with extra problems of the same weeks
        i = int(rng.integers(0, N_PART)); w = int(rng.choice([3, 4]))
        p = int(rng.integers(1, 7)) + (0 if w == 3 else 6)
        if (i, w, p) not in plan:
            plan.append((i, w, p))
    rows = []
    start = {3: pd.Timestamp("2023-07-10 09:00"), 4: pd.Timestamp("2023-07-17 09:00")}
    unsolved = set(rng.choice(len(plan), N_UNSOLVED, replace=False).tolist())
    dlev = {"Very Easy": -0.5, "Easy": 0.0, "Medium": 0.4, "Hard": 0.8}
    for r, (i, w, p) in enumerate(plan):
        control = (half[i] == "A") == (w == 3)       # generator's own rule: half A is Control in week 3
        lt = np.log(18) + ability[i] + dlev[prob_diff[p]] + (0 if control else np.log(EFFECT)) + rng.normal(0, 0.5)
        t = int(np.clip(round(np.exp(lt)), 2, 150))
        uns = r in unsolved
        rows.append(dict(Participant_ID=pid[i], Submitted_At=start[w] + pd.Timedelta(minutes=int(rng.integers(0, 7 * 24 * 60))),
                         Week=w, Problem_ID=p, Solved="No" if uns else "Yes",
                         Total_Time_Spent="" if (uns and rng.random() < 0.5) else str(t),
                         Python_Proficiency=prof[i], Debugging_Time_Ratio=DEBUG[min(4, int(rng.exponential(1.2)))],
                         Difficulty_Level=prob_diff[p], _arm="Control" if control else "Copilot", _dup=0, _uns=int(uns)))
    # duplicates: a second survey for the same problem, sent later, among solved rows
    solved_idx = [r for r in range(len(rows)) if not rows[r]["_uns"]]
    for r in rng.choice(solved_idx, N_DUP, replace=False):
        x = dict(rows[r]); x["Submitted_At"] = x["Submitted_At"] + pd.Timedelta(hours=int(rng.integers(1, 48)))
        x["Total_Time_Spent"] = str(int(x["Total_Time_Spent"]) + int(rng.integers(1, 10))); x["_dup"] = 1
        rows.append(x)
    df = pd.DataFrame(rows).sort_values("Submitted_At", kind="stable").reset_index(drop=True)
    df["Submitted_At"] = df["Submitted_At"].dt.strftime("%m/%d/%Y %H:%M")
    df["_rowid"] = np.arange(len(df))
    keep = [c for c in df.columns if not c.startswith("_")]
    df[keep].to_csv(os.path.join(out, "surveys.csv"), index=False)
    df[["_rowid", "Participant_ID", "Problem_ID", "_arm", "_dup", "_uns"]].to_csv(os.path.join(out, "truth.csv"), index=False)
    pd.DataFrame({"Participant_ID": pid, "Half": half}).sort_values("Participant_ID").to_csv(
        os.path.join(out, "assignment.csv"), index=False)
    # quality: one row per (participant, problem) solution in the repositories; blanks where no result
    q = df[df["_dup"] == 0][["Participant_ID", "Problem_ID", "_arm"]].copy()
    cop = (q["_arm"] == "Copilot").to_numpy()
    n = len(q)
    q["Unit_Test_Success_Ratio"] = np.round(np.clip(rng.beta(4, 2, n) + 0.08 * cop, 0, 1), 2)
    q["Bugs"] = rng.poisson(np.where(cop, 0.15, 0.6))
    q["Code_Smells"] = rng.poisson(np.where(cop, 1.0, 2.2))
    q["Vulnerabilities"] = 0
    q.iloc[int(rng.integers(0, n)), q.columns.get_loc("Vulnerabilities")] = 1
    q = q.astype({c: str for c in ["Unit_Test_Success_Ratio", "Bugs", "Code_Smells", "Vulnerabilities"]})
    blank = rng.random(n) < 0.3
    for c in ["Unit_Test_Success_Ratio", "Bugs", "Code_Smells", "Vulnerabilities"]:
        q.loc[blank, c] = ""
    q.drop(columns="_arm").sort_values(["Participant_ID", "Problem_ID"]).to_csv(os.path.join(out, "quality.csv"), index=False)
    print(f"made-up files in {out}: {len(df)} survey rows, {df.Participant_ID.nunique()} participants")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1597)
