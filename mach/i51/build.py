import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

# The 8051 assembler (I51-PLAN M3.2). Built and tested on its own until
# the stc12 platform uses it.
build_as(name="as", arch="i51")
