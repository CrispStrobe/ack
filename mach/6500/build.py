import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_cg = importlib.import_module("mach.proto.cg.build").build_cg

# The MOS 6500 assembler and code generator (EM22 model) are built and tested
# on their own until the eater65c02 platform uses them; the same pattern as
# mach/i51 and mach/mc6800.
build_as(name="as", arch="6500")
build_cg(name="cg", arch="6500")
