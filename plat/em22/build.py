from build.ab import export

export(
    name="tools",
    items={"$(PLATIND)/descr/em22": "./descr"},
    deps=["util/ass"],
)

export(
    name="bootstrap",
    items={
        "$(PLATIND)/em22/libsys.a": "./libsys",
        "$(PLATIND)/em22/libend.a": "mach/em22/libend+lib_em22",
    },
    deps=[
        ".+tools",
        "lang/cem/libcc.ansi+all_em22",
        "lang/pc/libpc+all_em22",
        "util/ack+all",
        "util/ass+all",
        "plat/em22/include+all",
    ],
)

export(name="all", deps=[".+bootstrap", "lang/basic/lib+all_em22",
                          "lang/fortran/lib+all_em22", "lang/m2/libm2+all_em22",
                          "lang/occam/lib+all_em22"])
