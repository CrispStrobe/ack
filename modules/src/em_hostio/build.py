from build.c import hostclibrary

hostclibrary(name="em_hostio", srcs=["./hostio.c"],
             hdrs={"em_hostio.h": "./em_hostio.h"}, deps=["h"])
