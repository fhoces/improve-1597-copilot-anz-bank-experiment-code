# Improvement report: code for the productivity result of the GitHub Copilot experiment at ANZ Bank

| | |
|---|---|
| Study | The Impact of AI Tool on Engineering at ANZ Bank: An Empirical Study on GitHub Copilot within Corporate Environment |
| Authors | Sayan Chatterjee, Ching Louis Liu, Gareth Rowland and Tim Hogarth, 2024 |
| Version used | arXiv 2402.05636, version 2 of 17 April 2024, https://arxiv.org/abs/2402.05636v2 |
| Census score before | 3 of 7: method described in detail; no code or data published |
| Census score after | 4 of 7: the code now exists; it cannot run on the authors' data, which are internal records of the bank; mark "our code, never run on the authors' data" |
| Date | 29 December 2026 |
| Done by | Opus 5.5 (search, code and tests), under the census project's improvement protocol |
| Cost | 3.98 dollars at API list prices: 2.10 for the searches, the code and its checks and 1.88 for the second check and this repository |

## 1. Summary
The paper describes its experiment and its analysis in detail, and no code or data have been published: the survey answers, unit test results and code reviews are internal records of the bank. This improvement adds Python code, written from the paper, that goes from the per-challenge survey records of the experiment to its main result (engineers with GitHub Copilot spent 42.34 percent less time per problem than without it, page 11) and to the one-sided Wilcoxon signed rank tests of Table 2. **It has no result: it has never been run on the bank's data, and the made-up files it was tested on give no number of the paper.** The score moves from 3 to 4 because the code now exists, and for no other reason.

## 2. What the authors published
The paper, on arXiv (versions 1 and 2, word for word the same apart from two words of the title) and in the AIRCC conference proceedings (CSIT volume 14, number 7). No code, no data and no supplement. Searches when the study was scored (22 and 23 December 2026): the arXiv page, the publisher's page, GitHub, Zenodo, DataCite, Hugging Face; OSF, Harvard Dataverse and openICPSR refused or failed then. Searched again on 29 December 2026: the DataCite index by title, authors and DOI (it covers Harvard Dataverse, openICPSR, Zenodo, Dryad, Mendeley Data, figshare and OSF): nothing; three GitHub repository searches ("ANZ copilot experiment", "copilot ANZ bank", "anz github copilot"): nothing; the arXiv page: still version 2, with no link to code or data.

## 3. What was improved
A module, a runner and a settings file, in `improved/code/`.
- `chain.py` reads three files of the kind the paper describes: the week 3 and week 4 challenge surveys (one row per survey sent), the random split of participants in halves, and the unit test and SonarQube results per solution. It removes duplicate surveys and unsolved problems (section 4.7), gives each row its arm from the half and the week (the halves swap in week 4, section 3), and builds Table 1 (time summary and counts by group), the overall improvement in percent (formula box, page 11), Table 3 (improvement by Python proficiency, Novice counted with Beginner and Expert with Advanced) and the unit test difference (page 12).
- The same module runs the paired, one-sided Wilcoxon signed rank tests of Table 2 for time, unit test success, bugs and code smells, and skips vulnerabilities when too few are non-zero, as the paper does. The test is written out in full: exact p when there are no ties or zero differences, otherwise the normal approximation with tie and continuity corrections, as in R's default. It reports the number of pairs both before and after zero differences are dropped.
- `run_all.py` runs everything with one command and writes the tables, the kept rows, the main number and the list of choices. A missing input stops the run with its name. Rows dropped at any step are counted in the output, never silently.
- `settings.json` holds every choice of section 6 and the names of the columns, so the code can be pointed at files whose columns are named differently.

## 4. How it was checked
All by Opus 5.5, in the census project's working folder.
- Made-up files (`improved/test/make_fake.py`) with the shapes the paper describes: 200 survey rows from 110 participants, 6 duplicate surveys and 22 unsolved problems, blanks in the time of some unsolved rows, some participants in both weeks, quality results missing for some solutions. The time effect in the generator is our own number. No printed result of the paper is in the generator or its files.
- `test_all.py` compares every output, for two seeds, with an independent computation written in the test (plain pandas and the Wilcoxon test of SciPy) and with the generator's own record of each row's arm: 62 of 62 checks pass. Our exact signed rank distribution equals SciPy's for 8, 17 and 22 pairs.
- `planted.py` runs the tests on seven copies of the code, each with one wrong step: unsolved rows kept, the percent taken over the Copilot mean, medians in place of means, week 4 not reversed, the quality results joined on the problem only, medians within a participant, the last copy of a duplicate kept. All seven make the tests fail.
- The whole run and the tests were repeated from a clean copy in a new folder: same files, byte for byte.
- Step checks on numbers the paper prints (`printed_checks.py`; they carry no level). The percent from the two Table 1 means is 42.35; the paper prints 42.34 in the formula box and 42.36 in the text, and both lie in the range 42.32 to 42.38 that the rounding of the two means allows. The three Table 3 percents agree with their printed means (52.27, 41.61, 40.48). 200 minus 6 minus 22 is 172, and each block of Table 1 counts sums to 82 and 90, together 172. For Table 2, the p of 0.001 for time agrees with the normal approximation from the printed sample size and W (0.0006); the other three printed p values cannot be recomputed from the table, because the ties and zero differences behind them are not printed. For bugs and code smells the printed p values are larger than the values without ties; for unit test success the printed 0.060 is smaller than both one-sided values without ties (0.16 and 0.84). The definition of W, the ties and the zero differences behind Table 2 are not printed, so no convention was settled from them.

A second check by a new agent (29 December 2026) wrote its own version of the main step from the paper and the frozen note, ran it on the same made-up files and got the same percent (44.2750 on the made-up files), ran the code and tests from a clean copy with the same outputs, and planted three more errors (duplicates defined as exact copies, unsolved read from a blank time, the percent from participant means): the tests caught all three.

## 5. What it does not do
It gives no number of the paper. It has never run on the bank's records, which are not public. It does not rebuild the sentiment surveys (Table 4), the Copilot usage metrics of section 4.1, the figures, or the unit tests and SonarQube reviews themselves: those results are read from a file. It does not grade the correctness of solutions; it reads the answer from the survey (or from a grading column, by a switch).

## 6. Choices the paper does not state
Each is a switch in `settings.json`, with its place in the paper in `out/choices.tsv`. The same file also lists the choices fixed in the code (the sign of the paired difference, the definition of W, which count stands for the paper's sample size, the answers read as unsolved, rows with a blank time, the reading of the submission dates). The ones that can move the main number:
- Which copy of a duplicate survey stays: the first sent (default) or the last.
- Where "could not solve the problem" comes from: the survey answer (default) or the team's grading.
- The arm of a row: from the random half and the week (default), or from a group column if the file has one.
The ones that move only the test of Table 2:
- What a pair is: one participant, with the mean of the participant's kept times in each arm (default; the paper's reason for the test is that the same people are in both groups), or one problem.
- The summary within a pair: mean (default) or median.
- Zero differences: dropped (default) or kept in the ranking (Pratt).
- The p value: exact when possible, else normal approximation (default, as R), or always exact, or always normal. The software of the paper is not named.
Others: the order of the two cleaning steps (the paper's order); which half started as the Control group (a label only); the quality tests on the 172 kept rows (default) or all rows (not built); the smallest number of non-zero values for a quality test (5, our cut-off; the paper had 1 and did not test); the unit test difference as a relative change (default) or in points.

## 7. How to get the data
The records belong to ANZ Bank: the week 3 and week 4 challenge surveys, the assignment of participants to halves, and the unit test and SonarQube results of the solutions in the bank's GitHub repositories. Access would have to come from the authors or the bank. Nothing was obtained in this improvement. The repository holds no data.

## 8. How to run it
Python 3.11 with pandas 2.2, NumPy 1.26 and SciPy 1.13 (SciPy is used by the tests only).
- On real files: put `surveys.csv`, `assignment.csv` and `quality.csv` in one folder, map their column names in `code/settings.json`, then `python3 code/run_all.py <folder> <out folder>`.
- On made-up files: `python3 test/make_fake.py test/fake` then `python3 code/run_all.py test/fake out/fake`.
- Tests: `python3 test/test_all.py code out/tests-made-up.txt`, `python3 test/planted.py out/planted.txt`, `python3 test/printed_checks.py out/printed_checks.txt`.

## 9. Files
- `original/`: nothing; the authors published no code or data.
- `improved/code/`: `chain.py`, `run_all.py`, `settings.json`.
- `improved/test/`: the generator of made-up files, the tests, the planted errors, the step checks on printed values and their targets (`printed_targets.tsv`, the only place where numbers of the paper are typed).
- `improved/out/`: the outputs on made-up files, `checks.txt` (every check with its pair of numbers) and `choices.tsv`.
