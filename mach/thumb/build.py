from mach.proto.mcg.build import build_mcg

# The assembler (mach/thumb/as) does not exist yet, so only the code
# generator is declared here. See doc/THUMB-FEASIBILITY.md.
build_mcg(name="mcg", arch="thumb")
