# Contributing

Useful contributions are evidence, not conclusions.

## The bar

Every claim in this repository has a search, a disassembly or a string scan behind it, and
the command to reproduce it. A pull request that says "the gate is probably in X" without
the instruction-level detail will be asked for it. A pull request that says "I searched X
and here is why it is not the gate" is exactly as welcome as a positive finding.

## Ways to contribute

- **A new candidate location** — open the *I found a new candidate location* issue. Include
  the function, the address, the disassembly, and what the comparison is actually testing.
- **A ruled-out location** — add a row to `docs/negative-results.md` with the search you ran
  and the result. Rows are cheap; wasted afternoons are not.
- **Hardware** — see the *I have hardware* issue template. This is the highest-value
  contribution by a wide margin.
- **A decryption failure** — open the *decryption* issue with the parser output.
- **Documentation** — corrections to offsets, sizes or field names, with the file and
  command that show the right value.

## Ground rules

1. **No firmware in the repository.** Not a `.dat`, `.fdat`, `.tar`, `.dmg`, not an extracted
   binary, not a 64 KB "sample". Quote a few bytes of a header in a document instead. The
   `.gitignore` covers the common cases; do not fight it.
2. **No patched images.** Findings are static analysis. A patch to a Sony image is not
   reviewable and not distributable here.
3. **Say when you are guessing.** "Probably", "consistent with" and "unverified" are fine
   words. Pretending a hypothesis is a finding is not.
4. **Do not overstate the negative.** "Not in userspace" and "not in userspace, kernel or any
   of 123 modules" are very different claims, and only the second is supported by the
   evidence currently in `docs/negative-results.md`.

## Style

- Python: stdlib where possible, one file per tool, `main()` returning an exit code,
  docstring with `Usage:`.
- Markdown: tables for anything enumerable, absolute offsets, and a command for every
  number that came from a tool.
- Addresses: virtual addresses for ELF, file offsets for raw blobs, always labelled.

## Before you open a pull request

```bash
# scripts run cleanly
for f in scripts/*.py; do python3 -c "import ast,sys; ast.parse(open('$f').read())"; done

# nothing binary sneaked in
git status --porcelain | grep -E '\.(dat|fdat|tar|dmg|bin)$' && echo "STOP: firmware staged"

# the headline result still reproduces
LIB=fw_extracted/nflasha15_extracted/lib/libInfraRemote.so
python3 scripts/find_cmp.py "$LIB" 15    # expect 7
python3 scripts/find_cmp.py "$LIB" 30    # expect 0
```
