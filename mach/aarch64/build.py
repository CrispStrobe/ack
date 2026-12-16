from mach.proto.mcg.build import build_mcg

# Standalone EM44W backend checkpoint. No installed platform or ELF writer.
build_mcg(name="mcg", arch="aarch64")
