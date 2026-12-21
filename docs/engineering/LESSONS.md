# Engineering lessons

Append only. One entry per lesson: what happened, what to do. Newest section last.

## 21 December 2026 — EVI-001C
1. **Check which code a test imports.** An editable environment made for another checkout loaded old code without an error.
   Use one environment per checkout, outside the repository, and print `cio_agent.__file__` first.
2. **A float sum of exact amounts is not exact.** 7,419 of 20,000 random books in cents gave a total whose shortest decimal
   is not the true sum. Recompute totals from the operands.
3. **Percentages lose digits before amounts do.** `pd.to_numeric` is safe to 15 significant digits and unreliable from 16;
   LIQ-002a protected amounts only.
4. **`$` accepts a trailing newline in Python regular expressions.** Use `fullmatch`. A mutant covers it.
5. **A reference has its own domain.** The EVI-001A oracle refuses a text above 256 characters, so a total of large operands
   can exceed it. The test applies the formula to fractions there; the oracle was not modified.
6. **Keep third-party reference files byte for byte.** The linter asked to rewrite the oracle. It is stored as
   `.py.txt` with a SHA-256 test rather than reformatted or exempted in the linter's configuration.
7. **Mutants need a reason to fail.** Read how each one is caught, and fail the test when its pattern no longer applies.
8. **A temporary folder name can break a screen test.** `test_setup_screen_is_plain` shows the workspace path and refuses
   anything that looks like a run identifier; a folder named with 12 digits failed it. Use a neutral folder.
