from build import PLATS
from build.ack import ackclibrary

if "atmega328p" in PLATS:
    ackclibrary(name="lib_atmega328p", srcs=["./libem.s"], plat="atmega328p")
