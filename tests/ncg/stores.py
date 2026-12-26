"""Check that NCG verification preserves assembly for indirect stores."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys


def main(ack, output):
    for target in ("linuxarm", "linuxppc"):
        assembly = []
        for enabled in ("0", "1"):
            path = output / f"{target}-aliases-{enabled}.s"
            path.unlink(missing_ok=True)
            subprocess.run([ack, "-m" + target, "-O3", "-c.s", "mach/arm/tests/aliases.c",
                            "-o", path], env=dict(os.environ, ACK_NCG_VERIFY=enabled), check=True)
            assembly.append(path.read_bytes())
        if not assembly[0] or assembly[0] != assembly[1]:
            sys.exit(f"{target}: missing or different assembly with ACK_NCG_VERIFY")
        print(target, "aliases.s SHA-256", hashlib.sha256(assembly[0]).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
