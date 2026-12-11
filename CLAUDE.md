# CLAUDE.md

Lab investigation repo: removing uncured PAA/PAH polyelectrolyte multilayers from the
PEEK needle, sample loop and tubing of a Waters ACQUITY UPLC I-Class.

- Start with README.md, docs/background.md (hypotheses, literature) and
  docs/compatibility-and-safety.md (hard limits: no conc. HNO3/H2SO4 on PEEK; caution with
  THF/DCM/DMSO; never go from salt/NaOH straight to organic; remove the column).
- Never edit files in data/raw/. Derived data goes in data/processed/.
- Anything with SYNTHETIC in its name is demo data, never results.
- Analysis: `python -m analysis.removal <csv>`; tests: `pytest analysis/tests`.
- Cite sources for chemistry claims in literature/references.md; mark unverified limits as such.
