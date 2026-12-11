# 03 — In-system cleaning of needle, loop and tubing

**Draft. Fill in the cleaner and times from the coupon screen, and check every step against
`docs/compatibility-and-safety.md` and the Waters I-Class guide before running.**

## Before you start

- Record baseline: system pressure at a fixed flow with a union in place of the column;
  a blank injection and a probe-standard injection (for comparison after cleaning).
- Remove the column, fit a union. Bypass or disconnect the detector, or route to waste.
- Prepare cleaner fresh, filter (0.2 µm). Prepare plenty of water (≥ 18 MΩ·cm).
- Set needle wash, seal wash and purge solvents to water.

## Sequence (template)

| Step | Solvent | Flow / action | Time | Notes |
|---|---|---|---|---|
| 1 | Water | 0.2–0.5 mL/min | 10 min | Displace organic; avoid salt precipitation later |
| 2 | Cleaner (e.g. 0.1 M NaOH) | Low flow, e.g. 0.1–0.2 mL/min, through needle + loop | 30 min | Watch pressure |
| 3 | Cleaner | Static soak (stop flow, needle/loop filled) | 30–60 min | Only if the screen showed time dependence |
| 4 | Cleaner | Repeated full-loop injections of cleaner from a vial | 10× | Reaches the needle exterior/seat and loop as the sample does |
| 5 | Water | 0.2–0.5 mL/min | ≥ 20 min | Until effluent pH is neutral (check with pH paper) |
| 6 | Optional polish (e.g. 50:50 IPA:water) | | 15 min | Only after water |
| 7 | Method solvents | | Re-equilibrate | Restore wash/purge solvents |

Deliver the cleaner either from a pump line (whole downstream path) or as large-volume
injections from a vial (needle, needle seat, loop, valve) depending on where the film is.

## Log

Record every run in `experiments/logs/` (copy `experiments/logs/TEMPLATE.md`):
pressures before/during/after, volumes, times, any leaks, effluent pH.
