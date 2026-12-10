# External references

Prior art and dependencies, and what each one actually contributed to this repository.

## fx30_fw — OlliV

<https://github.com/OlliV/fx30_fw>

The CXD90057 decryption toolchain. `scripts/decrypt_fdat.py` is a thin wrapper: it locates
the tool, forwards the arguments, and documents the cipher as far as it can be observed
(AES-128-ECB, LV0 key, 1024-byte re-keying, 4-byte stream offset, 5 KiB trailing padding).
The re-keying details are fx30_fw's work, not mine.

## fwtool.py — ma1co

<https://github.com/ma1co/fwtool.py>

Sony firmware container parsing and extraction, and the reference for what a UFU/FDAT
package is. Used to unpack the lens package before the parsers here were written; kept as a
cross-check afterwards.

## E-mount-protocol-RE — weiziqian

<https://github.com/weiziqian/E-mount-protocol-RE>

The lens handshake and the ID ranges: Sony `0x8000–0xBFFF`, third-party `0xC000–0xFFFF`,
ID at `0x07 pl[9..10]`. Their README's open question — what the main processor does with the
ID — is the question this repository answers, negatively.

## ArcaneLantern

<https://github.com/ArcaneLantern>

Open Gate patching on 12 Sony bodies, and the finding that sensor readout speed is a hard
limit for video framerate. The 15 fps stills burst removal is an open goal there; they have
stated they do not have A1 or A9 hardware.

## fail0verflow

<https://fail0verflow.com/>

Disclosed the PS3 LV0 key in 2011. Sony still uses it here: the AES key for both packages
is `SHA-256("")[:16]`, the same value.

## Magic Lantern / CHDK

<https://magiclantern.fm/>, <https://chdk.fandom.com/>

Not directly applicable to E-mount, but the EF protocol documentation and the practice of
publishing negative results both come from that community.

## Licensing note

Every project above is either MIT, GPL, or public documentation. No code from them is
vendored into this repository; `scripts/*.py` is original and MIT, and the external tools
are invoked or cloned separately under their own terms.
