# A-E1S evidence: completeness parity and the incomplete-manifest limit, before and after

27 December 2026. Lot A-E1S (owner: "Oui, les deux", recorded in `ADDENDUM-L3-DECISIONS.md`, outside this repository),
from the L-3R review findings R-m2 (parity part), R-M10 and R-m6. Contract version unchanged: 2.2.0. Synthetic data only.

## 1. Completeness, Python validator against the browser rules

Each line sets `inputs[1].completeness` (policy.csv) of `contract/examples/valid_with_findings.json` and reads the state of
the whole file in both validators. Before: the files of `44433eb`. After: this lot.

### Before (`44433eb`), verbatim
```text
commit 44433eb: completeness of policy.csv -> (python state, browser state)
  "100"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100%"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100%%"                      python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100 %"                      python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100abc"                     python BLOCKED_DATA_QUALITY   browser DATA_QUALITY_CLEARED     <-- differ
  "100 abc"                    python BLOCKED_DATA_QUALITY   browser DATA_QUALITY_CLEARED     <-- differ
  " 100"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100 "                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "\t100\n"                    python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "+100"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1e2"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1E2"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100.0"                      python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100."                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1_00"                       python DATA_QUALITY_CLEARED   browser BLOCKED_DATA_QUALITY     <-- differ
  "1__00"                      python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "nan"                        python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "NaN"                        python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "inf"                        python DATA_QUALITY_CLEARED   browser BLOCKED_DATA_QUALITY     <-- differ
  "+inf"                       python DATA_QUALITY_CLEARED   browser BLOCKED_DATA_QUALITY     <-- differ
  "infinity"                   python DATA_QUALITY_CLEARED   browser BLOCKED_DATA_QUALITY     <-- differ
  "Infinity"                   python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "-Infinity"                  python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "0x64"                       python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  ""                           python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "%"                          python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "\u0661\u0660\u0660"         python DATA_QUALITY_CLEARED   browser BLOCKED_DATA_QUALITY     <-- differ
  "100\u00a0"                  python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "99.9999"                    python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "99.99999999999999999"       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1e3"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  ".5e3"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100e-0"                     python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1e"                         python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "100%abc"                    python BLOCKED_DATA_QUALITY   browser DATA_QUALITY_CLEARED     <-- differ
  "abc100"                     python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
```

### After (this lot), verbatim
```text
this lot (working tree before commit): completeness of policy.csv -> (python state, browser state)
  "100"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100%"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100%%"                      python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100 %"                      python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100abc"                     python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "100 abc"                    python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  " 100"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100 "                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "\t100\n"                    python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "+100"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1e2"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1E2"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100.0"                      python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100."                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1_00"                       python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "1__00"                      python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "nan"                        python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "NaN"                        python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "inf"                        python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "+inf"                       python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "infinity"                   python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "Infinity"                   python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "-Infinity"                  python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "0x64"                       python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  ""                           python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "%"                          python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "\u0661\u0660\u0660"         python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "100\u00a0"                  python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "99.9999"                    python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "99.99999999999999999"       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1e3"                        python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  ".5e3"                       python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "100e-0"                     python DATA_QUALITY_CLEARED   browser DATA_QUALITY_CLEARED  
  "1e"                         python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "100%abc"                    python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
  "abc100"                     python BLOCKED_DATA_QUALITY   browser BLOCKED_DATA_QUALITY  
```

Eight texts differed; none differs now. Where they differed, the blocking result was kept: the browser now blocks
`"100abc"`, `"100 abc"` and `"100%abc"` (parseFloat read a prefix), and **Python now blocks five texts it used to clear**:
`"1_00"`, `"inf"`, `"+inf"`, `"infinity"` and `"١٠٠"` (Arabic-Indic digits), which parseFloat cannot read. `"Infinity"`
and `"100\u00a0"` are read as at least 100 by both and stay cleared (a known oddity, unchanged: the proposed 3.0 gives a
whole-string pattern). The engine never writes `completeness`; only edited or foreign files carry it.

How: both validators read the text both ways, as Python's `float()` (after removing trailing `%`) and as JavaScript's
`parseFloat()`, and keep the lower value; an unreadable reading counts as -1. Each re-implements the other's reading; a
seeded test of 3,000 strings (signs, exponents, underscores, `%`, Unicode spaces and digits) checks that both readings
match the real ones exactly. That test found one emulation error during the work (Python's `float()` strips U+0085 but not
U+001C to U+001F), corrected before commit.

## 2. Incomplete input list (R-M10)

Command line, a file listing only `portfolio.csv`, before (`44433eb`) and after, verbatim (paths shortened):
```text
before:
DATA_QUALITY_CLEARED   one.json
exit 0

after:
DATA_QUALITY_CLEARED   one.json
  limit      1 of 6 required files listed: this result is not proof of a complete review (contract 2.2 does not require every source file to be listed)
exit 0
```
A file listing all six prints instead "note: contract 2.2 does not require every source file to be listed; this file lists
all six". Both data-check screens (Data checks, Technical checks) now show "1 of 6 required files listed: not a complete
review" / "1 sur 6 fichiers requis listés : revue incomplète" beside "All passed"; a complete file shows nothing new.
Verdicts and exit codes are unchanged.

## 3. The new tests on the old code

`contract/tests/test_completeness_and_listing.py` and `tests/test_listed_inputs_ui.py` (Chromium), copied onto a
`git archive` of `44433eb`, verbatim summary:
```text
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[18]
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[19]
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[20]
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[21]
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[22]
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[23]
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[24]
FAILED contract/tests/test_completeness_and_listing.py::test_completeness_gives_the_same_blocking_verdict_in_both[25]
FAILED contract/tests/test_completeness_and_listing.py::test_each_validator_reproduces_the_other_reading
FAILED contract/tests/test_completeness_and_listing.py::test_an_incomplete_input_list_keeps_its_verdict_and_the_count_agrees
FAILED contract/tests/test_completeness_and_listing.py::test_the_command_line_prints_the_limit_with_the_verdict
FAILED tests/test_listed_inputs_ui.py::test_both_data_check_screens_say_how_many_required_files_are_listed[en]
FAILED tests/test_listed_inputs_ui.py::test_both_data_check_screens_say_how_many_required_files_are_listed[fr]
13 failed, 31 passed in 2.53s
```
On this lot: all pass (41 + 3).
