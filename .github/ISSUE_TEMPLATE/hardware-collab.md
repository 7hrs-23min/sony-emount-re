---
name: I have hardware and want to collaborate
about: A1 / A9 hardware access, JTAG, or a logic analyzer
title: "[hardware] "
labels: hardware
---

**What hardware**

- Body model and firmware version:
- JTAG / SWD access: yes / no / untested
- SPI bus access: yes / no / untested
- USB service mode: yes / no

**What you can do**

- [ ] Capture SPI traffic during a burst
- [ ] Breakpoint on the CXD90057 SPI transmit register
- [ ] Compare first-party vs. third-party lens handshakes
- [ ] Flash and restore the body

**What you need**

The userspace, kernel and module map is in this repository. The open questions are all
below Linux — see `findings/fps-investigation.md`.
