"""Step checks on values the paper prints (no level: arithmetic on printed results). Targets in test/printed_targets.tsv.

    python3 test/printed_checks.py [<out file>]
"""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "code"))
import chain

T = {}
for l in open(os.path.join(HERE, "printed_targets.tsv")).read().splitlines()[1:]:
    k, v, place = l.split("\t")
    T[k] = (v, place)
out = []


def rule(ours, printed, digits):
    within = abs(ours - printed) <= 0.04 * abs(printed) and (ours > 0) == (printed > 0)
    rounds = round(ours, digits) == round(printed, digits)
    return "match" if within and rounds else ("within 4 percent, does not round to the printed digits" if within else "miss")


c, k = float(T["mean_time_control"][0]), float(T["mean_time_copilot"][0])
pct = (c - k) / c * 100
lo, hi = (c - .005 - (k + .005)) / (c - .005) * 100, (c + .005 - (k - .005)) / (c + .005) * 100
lo2 = (c + .005 - (k + .005)) / (c + .005) * 100
lo, hi = min(lo, lo2, (c - .005 - (k - .005)) / (c - .005) * 100), max(hi, lo2)
for key in ("improvement_formula_box", "improvement_text"):
    p = float(T[key][0])
    out.append(f"(a) percent from Table 1 means\t{pct:.4f}\tprinted {p} ({T[key][1]})\t{rule(pct, p, 2)}; "
               f"range from the rounding of the two means {lo:.3f} to {hi:.3f}: {'inside' if lo <= p <= hi else 'outside'}")
for key in ("t3_beginner", "t3_intermediate", "t3_advanced"):
    a, b, p = map(float, T[key][0].split(","))
    v = (a - b) / a * 100
    d = len(T[key][0].split(",")[2].split(".")[1])
    out.append(f"(b) {key}\t{v:.4f}\tprinted {p}\t{rule(v, p, d)}")
n200, dup, uns, kept = (int(T[x][0]) for x in ("collected", "duplicates", "unsolved", "kept"))
out.append(f"(c) collected minus duplicates minus unsolved\t{n200 - dup - uns}\tprinted {kept}\t{'match' if n200 - dup - uns == kept else 'miss'}")
for key in ("t1_proficiency", "t1_debugging", "t1_difficulty"):
    a, b = (sum(map(int, x.split(","))) for x in T[key][0].split("|"))
    out.append(f"(c) {key} sums Control, Copilot, total\t{a}, {b}, {a + b}\tprinted kept {kept}\t{'match' if a + b == kept else 'miss'}")
for key in ("w_time", "w_unit", "w_bugs", "w_smells"):
    n, w, p, alt = T[key][0].split(","); n, w, p = int(n), float(w), float(p)
    # exact, no ties, no zeros
    cnt = chain._exact_counts(n); tot = 2 ** n
    pe = sum(cnt[: int(w) + 1]) / tot if alt == "less" else sum(cnt[int(w):]) / tot
    mean, sd = n * (n + 1) / 4, math.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    z = (w - mean + 0.5) / sd if alt == "less" else (w - mean - 0.5) / sd
    pn = chain._norm_cdf(z) if alt == "less" else 1 - chain._norm_cdf(z)
    out.append(f"(d) {key} n {n} W {w:g} H1 {alt}\texact {float(pe):.6f}; normal with continuity, no ties {pn:.6f}\tprinted {p}\t"
               f"exact {'rounds to printed' if round(float(pe), 3) == p else 'differs'}; normal {'rounds to printed' if round(pn, 3) == p else 'differs'} (diagnostic: ties and zeros not printed)")
text = "\n".join(out) + "\n"
print(text)
if len(sys.argv) > 1:
    open(sys.argv[1], "w").write(text)
