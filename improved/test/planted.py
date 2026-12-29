"""Planted errors: each is a copy of code/ with one wrong step. test/test_all.py must fail on every one.

    python3 test/planted.py [<log file>]
"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(os.path.dirname(HERE), "code")
PLANTS = {
    "P1 wrong filter: unsolved rows kept": ("        return x[~bad]", "        return x"),
    "P2 wrong aggregation: percent over the Copilot mean": (
        'return m["Control"], m["Copilot"], (m["Control"] - m["Copilot"]) / m["Control"] * 100',
        'return m["Control"], m["Copilot"], (m["Control"] - m["Copilot"]) / m["Copilot"] * 100'),
    "P2b wrong aggregation: medians in the percent": ('m = d.groupby("Arm")[col].mean()', 'm = d.groupby("Arm")[col].median()'),
    "P3 wrong arm: week 4 not reversed": ("control = (ctl3 & wk3) | (~ctl3 & ~wk3)", "control = ctl3"),
    "P4 wrong merge key: quality joined on Problem_ID only": (
        'm = base.merge(qq, on=["Participant_ID", "Problem_ID"], how="left", validate="one_to_one")',
        'm = base.merge(qq.drop_duplicates("Problem_ID").drop(columns="Participant_ID"), on="Problem_ID", how="left")'),
    "P5 wrong pairing: medians within a participant": ('.agg(s["pair_summary"])', '.agg("median")'),
    "P6 wrong duplicate rule: last copy kept": ('keep=s["duplicate_keep"]', 'keep="last"'),
}

lines = []
for name, (old, new) in PLANTS.items():
    tmp = tempfile.mkdtemp(prefix="p1597-")
    code = os.path.join(tmp, "code")
    shutil.copytree(CODE, code)
    f = os.path.join(code, "chain.py")
    src = open(f).read()
    assert src.count(old) == 1, f"plant not applied: {name}"
    open(f, "w").write(src.replace(old, new))
    r = subprocess.run([sys.executable, os.path.join(HERE, "test_all.py"), code], capture_output=True, text=True)
    failed = [l.split("\t")[1] for l in r.stdout.splitlines() if l.startswith("FAILED")]
    caught = r.returncode != 0
    lines.append(f"{'caught' if caught else 'NOT CAUGHT'}\t{name}\t{len(failed)} checks failed: {'; '.join(failed[:4])}")
    shutil.rmtree(tmp)
text = "\n".join(lines) + f"\n{sum(l.startswith('caught') for l in lines)} of {len(lines)} planted errors caught\n"
print(text)
if len(sys.argv) > 1:
    open(sys.argv[1], "w").write(text)
sys.exit(0 if all(l.startswith("caught") for l in lines) else 1)
