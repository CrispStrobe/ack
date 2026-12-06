from mach.proto.mcg.build import build_mcg

# AVR (ATmega328P: Arduino Nano/Uno) code generator --- skeleton.
#
# EM22 model (16-bit int and pointers, 32-bit long).  The assembler
# (mach/avr/as) does not exist yet, so only the code generator is built; its
# output is checked against avr-as as an external oracle.  See
# doc/AVR-FEASIBILITY.md.
build_mcg(name="mcg", arch="avr")
