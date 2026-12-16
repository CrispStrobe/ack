#!/usr/bin/env python3
"""Use the installed ACK C frontend to check conversions after integer promotion."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE = """volatile signed char small = -3;
volatile unsigned char octet = 255;
volatile int negative = -1234;
volatile unsigned int positive = 32769U;
volatile long signed_wide = -16777217L;
volatile unsigned long unsigned_wide = 4294967295UL;

static int matches(void *object, unsigned char *expected, unsigned n) {
    unsigned char *p = (unsigned char *)object;
    while (n--)
        if (*p++ != *expected++) return 0;
    return 1;
}
int main(void) {
    float a = small;
    float b = octet;
    double c = negative;
    double d = positive;
    float e = signed_wide;
    double f = unsigned_wide;
    float g = unsigned_wide;
    static unsigned char ea[] = {0,0,64,192};
    static unsigned char eb[] = {0,0,127,67};
    static unsigned char ec[] = {0,0,0,0,0,72,147,192};
    static unsigned char ed[] = {0,0,0,0,32,0,224,64};
    static unsigned char ee[] = {0,0,128,203};
    static unsigned char ef[] = {0,0,224,255,255,255,239,65};
    static unsigned char eg[] = {0,0,128,79};
    if (!matches(&a,ea,4)) return 11;
    if (!matches(&b,eb,4)) return 12;
    if (!matches(&c,ec,8)) return 13;
    if (!matches(&d,ed,8)) return 14;
    if (!matches(&e,ee,4)) return 15;
    if (!matches(&f,ef,8)) return 16;
    if (!matches(&g,eg,4)) return 17;
    return 0;
}
"""

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', type=Path, required=True)
    parser.add_argument('--interpreter', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root, sdk = args.output.resolve(), args.sdk.resolve()
    interpreter = (args.interpreter or sdk / 'lib/ack/em_int').resolve()
    root.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, ACKDIR=str(sdk), TMPDIR=str(root))
    records = []
    for model in ('em22', 'em24', 'em44'):
        for opt in ('O0', 'O1'):
            for bad in (False, True):
                name = f'{model}-{opt}' + ('-wrong-byte' if bad else '')
                source, image = root / (name + '.c'), root / (name + '.out')
                source.write_text(SOURCE.replace('128,79', '129,79') if bad else SOURCE)
                built = subprocess.run([sdk / 'bin/ack', '-m' + model, '-' + opt, '-o', image, source],
                                       cwd=root, env=env, capture_output=True, timeout=60)
                if built.returncode or built.stderr or built.stdout:
                    raise ValueError((name, built))
                try:
                    observed = subprocess.run([interpreter, '-n1000000', image], cwd=root,
                                              env=env, capture_output=True, timeout=30)
                finally:
                    (root / 'int.core').unlink(missing_ok=True)
                if observed.returncode != (17 if bad else 0) or observed.stderr or observed.stdout:
                    raise ValueError((name, observed))
                records.append(dict(name=name, sourceSha256=digest(source), imageSha256=digest(image),
                                    exit=observed.returncode))
    result = dict(status='passed', checks=records, revision=json.loads((sdk / 'SOURCE.json').read_bytes())['revision'],
                  interpreterSha256=digest(interpreter))
    (root / 'frontend.json').write_text(json.dumps(result, indent=2) + '\n')
    print(len(records), 'frontend checks passed')

if __name__ == '__main__':
    main()
