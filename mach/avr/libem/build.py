from build import PLATS
from build.ab import simplerule
from build.ack import ackclibrary

# libem.s stays one file, which can be assembled as it is. The linker takes
# whole archive members, so cut the file at its "! member" lines.
MEMBERS = [
    "divu2", "rmu2", "dvi2", "rmi2",
    "asl2", "lsr2", "asr2",
    "mu4", "dvu4", "rmu4", "dvi4", "rmi4",
    "asl4", "lsr4", "asr4",
    "bls4", "enter", "leave", "trp", "trap_ecase",
]

if "atmega328p" in PLATS:
    for member in MEMBERS:
        simplerule(
            name=member,
            ins=["./libem.s"],
            outs=[f"={member}.s"],
            commands=[
                "awk '/^! member /{on = ($3 == \"" + member
                + "\")} on' $[ins] > $[outs]",
                "test -s $[outs]",
            ],
        )

    # Every member must be in the list above.
    simplerule(
        name="complete",
        ins=["./libem.s"],
        outs=["=complete.stamp"],
        commands=[
            "test `grep -c '^! member ' $[ins]` = " + str(len(MEMBERS)),
            "touch $[outs]",
        ],
    )

    ackclibrary(
        name="lib_atmega328p",
        srcs=[".+" + member for member in MEMBERS],
        deps=[".+complete"],
        plat="atmega328p",
    )
