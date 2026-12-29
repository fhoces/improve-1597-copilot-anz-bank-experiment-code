# Improvement of "The Impact of AI Tool on Engineering at ANZ Bank: An Empirical Study on GitHub Copilot within Corporate Environment" (Chatterjee, Liu, Rowland and Hogarth)

arXiv 2402.05636, version 2, April 2024, https://arxiv.org/abs/2402.05636

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the
paper by the census project, that goes from the records of the bank's experiment (weekly challenge surveys, the random halves, the quality
file) to the percent of time saved with GitHub Copilot by the paper's formula, its tests and Tables 1 to 3, with tests on made-up files.
Everything is in `improved/`. It holds none of the authors' materials and no data: `improved/test/fake` is made up.

## Where to get the original materials

- **The paper**: https://arxiv.org/abs/2402.05636. The authors published no code and no data.
- **The experiment records**: held by the bank.

## Running

Python 3 with numpy, pandas and scipy. From `improved/`:

    python3 test/make_fake.py test/fake               # made-up records
    python3 code/run_all.py test/fake out/fake        # the chain on the made-up files
    python3 test/test_all.py                          # checks against a separate computation
    python3 test/planted.py                           # planted errors, each must be caught

On the real files: set their names and columns in `code/settings.json`, then `python3 code/run_all.py <folder>`.
