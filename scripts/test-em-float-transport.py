#!/usr/bin/env python3
"""Check IEEE constants through the installed compact/readable EM converters.

No target execution is claimed here. The numeric strings must survive both
transport formats without being mistaken for EM data labels.
"""

import argparse
import os
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def run(tool, data, *, good=True):
    result = subprocess.run([str(tool)], input=data, capture_output=True, timeout=30)
    if result.returncode < 0 or (result.returncode == 0) != good:
        raise RuntimeError(str(tool) + ": unexpected exit " + str(result.returncode)
                           + "\n" + result.stderr.decode(errors="replace"))
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack-dir", type=Path, default=ROOT / ".obj/staging")
    args = parser.parse_args()
    suffix = ".exe" if os.name == "nt" else ""
    encode = args.ack_dir.resolve() / "lib/ack" / ("em_encode" + suffix)
    decode = args.ack_dir.resolve() / "lib/ack" / ("em_decode" + suffix)

    # Construct compact records directly from the public EM table. This tests
    # the decoder independently of the readable parser under examination.
    sections = (ROOT / "h/em_table").read_text().strip().split("\n\n")
    spec = {name: int(value) for name, value in (line.split() for line in sections[0].splitlines())}
    pseudo = {fields[0]: spec["fpseu"] + int(fields[1])
              for fields in (line.split() for line in sections[1].splitlines())}

    def small(value):
        assert 0 <= value < spec["ncst0"] - spec["zcst0"]
        return bytes([spec["zcst0"] + value])

    compact = spec["magic"].to_bytes(2, "little")
    compact += bytes([pseudo["mes"]]) + small(2) + small(4) + small(4) + bytes([spec["cend"]])
    values = ["inf", "-inf", "nan", "-nan", "0.0", "-0.0"]
    for width in (4, 8):
        for value in values:
            raw = value.encode("ascii")
            compact += bytes([pseudo["rom"], spec["fcon"]]) + small(width) + small(len(raw)) + raw
            compact += bytes([spec["cend"]])

    readable = run(decode, compact)
    for width in (4, 8):
        for value in values:
            token = ("+" if value in ("inf", "nan") else "") + value + "F" + str(width)
            if token.encode("ascii") not in readable:
                raise RuntimeError("readable EM is missing numeric token " + token
                                   + ": " + repr(readable))
    if run(encode, readable) != compact:
        raise RuntimeError("IEEE floating constants changed during compact/readable round trip")

    # Pipes must stay binary on Windows as well. Include CR/LF, the text-mode
    # end-of-file byte, an embedded NUL, and a byte above the ASCII range.
    raw = b"\r\n\x1a\x00\xff"
    binary = compact + bytes([pseudo["rom"], spec["scon"]]) + small(len(raw)) + raw
    binary += bytes([spec["cend"]])
    if run(encode, run(decode, binary)) != binary:
        raise RuntimeError("EM pipe transport changed binary string bytes")

    # Unprefixed identifiers remain labels, including names which resemble a
    # floating constant followed by its width marker.
    labels = b" mes 2,4,4\n rom inf,nan,infF8,nanF4\n"
    labels_compact = run(encode, labels)
    if run(encode, run(decode, labels_compact)) != labels_compact:
        raise RuntimeError("IEEE spellings changed an EM data label")

    signed = b" mes 2,4,4\n rom +infF4,-infF8,+nanF8,-nanF4,-0.0F8\n"
    signed_compact = run(encode, signed)
    if run(encode, run(decode, signed_compact)) != signed_compact:
        raise RuntimeError("signed readable floating constants changed")

    # Floating bit-pattern fixtures also contain negative integer constants.
    # Decode both compact signed widths without a signed-left-shift overflow.
    integers = b" mes 2,4,4\n loc -32768\n loc -2147483648\n loc 2147483647\n"
    integer_compact = run(encode, integers)
    if run(encode, run(decode, integer_compact)) != integer_compact:
        raise RuntimeError("compact signed integer boundary changed")

    malformed = ("+inF8", "+infinityF8", "+nanxF8", "+infI8", "+nan", "+INFF8", "-NaNF8")
    for value in malformed:
        run(encode, (" mes 2,4,4\n rom " + value + "\n").encode("ascii"), good=False)

    print("EM IEEE transport: 12 value/width cases, binary/label/signed/integer round trips, "
          + str(len(malformed)) + " malformed controls passed")


if __name__ == "__main__":
    main()
