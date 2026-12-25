#!/usr/bin/env python3
"""List the A1 libsencore JIRITSU command table (the Senser adjust-control group 0x1001).

The A1 kit's service commands are named @JIRITSU_* in libsencore.so. Each table record carries the
fixed bytes 01 10 (category 0x1001) and a one-byte command id; the wire command is 0x4000 | id.
The first four bytes of the record are not decoded here.

Usage:
    a1_service_commands.py <libsencore.so> [--json OUT]
"""
import argparse
import json
import re
import sys
from pathlib import Path

PATTERN = re.compile(rb"\x01\x10([\x01-\x12])@(JIRITSU_[A-Z0-9_]+)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="libsencore.so from BODYDATA 4.00")
    ap.add_argument("--json", help="write the table as JSON")
    args = ap.parse_args()
    data = Path(args.file).read_bytes()
    by_id = {}
    for m in PATTERN.finditer(data):
        cid = m.group(1)[0]
        name = m.group(2).decode("ascii")
        # The command name is the same in both copies of the table; keep the first.
        by_id.setdefault(cid, name)
    if not by_id:
        print("no @JIRITSU_ table records found", file=sys.stderr)
        return 1
    print("opcode  command")
    for cid in sorted(by_id):
        print("0x%04x  %s" % (0x4000 | cid, by_id[cid]))
    if args.json:
        Path(args.json).write_text(json.dumps(
            {("0x%04x" % (0x4000 | cid)): name for cid, name in sorted(by_id.items())}, indent=1) + "\n",
            encoding="utf8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
