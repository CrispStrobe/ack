import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_cg = importlib.import_module("mach.proto.cg.build").build_cg

# Old-style (non-NCG) Z80 assembler and EM->Z80 code generator.
build_as(name="as", arch="z80")
build_cg(name="cg", arch="z80")
