# Questions for Waters support

**Status (2026-12-13):** drafted. A copy was saved as a Gmail draft and has **not been sent**. Fill in the
`[bracketed]` items, add your regional Waters support address, then send it yourself. When an answer
arrives, give it to Claude word for word. Claude records it in [`decisions.md`](decisions.md) and updates the
rulings. Each question maps to a decision and a ruling:

| Question | Decision | Ruling it can settle |
|---|---|---|
| W1 pH range, brief pH 13 / pH 1 plugs | D1 | `PH_PLUG_1_13` |
| W2 static holds outside pH 2–12 | D1 | `PH_STATIC_EXTREME` |
| W3 valve materials; persulfate and Fe²⁺ | D2 | `WATERS_PS_FE` |
| W4 0.1 M nitric acid | D2 | `HNO3_0P1M_IN_SYSTEM` |
| W5 SDS in NaOH | D2 | `SDS_IN_SYSTEM` |
| W6 TUV flow cell limits | D2, D10 | (informs `FLOWCELL_EXPOSURE`) |
| W7 rotor seal and valve cartridge | D6 | — |

---

**Subject:** ACQUITY UPLC I-Class FL: chemical compatibility for cleaning a polymer residue from the sample path

Hello,

We have an ACQUITY UPLC I-Class system (standard, not Bio), serial number [SERIAL], with an FL (fixed-loop)
sample manager and a TUV detector. It runs flow injection with water as the mobile phase and no column. A
polyelectrolyte film (poly(allylamine hydrochloride) and poly(acrylic acid), not heat-cured) was coated onto
the PEEK needle, the 100 µL PEEK loop and the PEEK tubing to the detector, and we now need to remove it.

Before we choose a cleaning route, we need to confirm limits for the parts that stay on the instrument: the
FL injection valve (rotor seal and stator), the TUV flow cell, the stainless-steel parts of the flow path, and
the sample syringe and wash lines. In the plan we are considering:
- the pump pumps only water;
- each cleaner is drawn as a 100 µL plug through the needle into the loop;
- the plug is pushed through with water at 0.01 mL/min (about 10 min of contact), then flushed with water at
  0.2 mL/min;
- the detector can be disconnected during cleaner steps.

1. **pH range.** Is pH 2–12 the limit for the I-Class wetted path, in particular the FL injection valve and the
   TUV flow cell? Is a brief moving plug at pH 13 (0.1 M NaOH) or at pH 1 (0.1 M nitric acid), delivered as
   described above, acceptable?
2. **Static exposure.** Would a static hold with the flow stopped for up to 1 h at pH 13 or at pH 1 be
   acceptable for these parts?
3. **Valve materials.** What are the rotor seal and stator materials of the FL injection valve cartridge (we
   believe SKU 700006069)? Do they tolerate alternating plugs of 0.1 M sodium persulfate (pH about 5) and
   10 mM ferrous sulfate (pH 4–4.5) at room temperature, about 5 of each?
4. **Nitric acid.** Is 0.1 M nitric acid acceptable through the valve, the stainless-steel parts of the flow
   path and the TUV flow cell?
5. **SDS.** Is 1 % sodium dodecyl sulfate in 0.1 M NaOH acceptable? Is there any concern about SDS residue in
   the valve or the flow cell?
6. **TUV flow cell.** What are its pH and pressure limits during cleaning? Are any of the solutions above a
   problem for it if it stays connected?
7. **Parts.** Is the FL rotor seal sold separately, and what is its part number? Does valve cartridge
   700006069 fit our unit (serial number above)?

Thank you,

[Name]
[Lab, institution, phone]
