gmake
python3 tests/archiver/member-list.py
python3 scripts/test-c-source-metadata.py --staging .obj/staging --output .obj/em-library-reproducibility/source
python3 tests/archiver/padding.py --aal .obj/staging/bin/aal --output .obj/em-library-reproducibility/padding
python3 scripts/test-a68-library-metadata.py --staging .obj/staging --output .obj/em-library-reproducibility/a68-source
python3 scripts/test-em-opt-binary.py --staging .obj/staging
python3 scripts/test-native-numerics.py --require-long-bits=64 --arithmetic-only
python3 scripts/test-decimal-conversion.py --require-long-bits=64
python3 scripts/test-ieee-emission.py --require-long-bits=64
python3 scripts/test-em-float-transport.py
python3 scripts/test-assembler-floats.py
python3 scripts/test-m2-specials.py --platform linux386
python3 scripts/test-m2-specials.py --platform linux68k
python3 tests/inttypes/check-native.py --require-long-bits=64
python3 tests/inttypes/check-printf-native.py --require-long-bits=64
python3 scripts/test-host-subprocess.py
python3 scripts/test-host-tempfiles.py --ack .obj/staging/bin/ack
python3 tests/wide-integers/constant-errors.py --ack .obj/staging/bin/ack --compiler-source "$(git rev-parse HEAD)" --output .obj/em-library-reproducibility/wide-constants
python3 tests/wide-integers/initializer-unit.py --require-long-bits 64 --output .obj/em-library-reproducibility/em64-parser
python3 tests/wide-integers/em64-values.py --staging .obj/staging --output .obj/em-library-reproducibility/em64-values
python3 tests/wide-integers/em64-unsigned.py --staging .obj/staging --output .obj/em-library-reproducibility/em64-unsigned
