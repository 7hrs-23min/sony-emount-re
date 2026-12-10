---
name: I found a new candidate location for the FPS gate
about: A place in the firmware that might enforce the stills burst cap
title: "[candidate] "
labels: candidate
---

**Where**

- Package / partition / file:
- Virtual address:
- Function (if known):

**What the code does**

Paste the disassembly (use `scripts/disas_arm64.py FILE --around 0xADDR --context 12
--resolve-strings`).

```
```

**Why it could be the gate**

Does it compare a captured value against 15 or 30? Does it branch to a "limited" path?
Does it write a capped value back?

**How you ruled out the alternatives**

The table in `docs/negative-results.md` lists what is already excluded — say briefly why
this is not one of those.
