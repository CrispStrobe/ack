from build.ab import export

export(name="tools", items={"$(PLATIND)/descr/em44": "./descr"},
       deps=["util/ass+all"])

# Deliberately excludes Algol: its compiler is built using these libraries.
export(name="bootstrap", items={
    "$(PLATIND)/em44/libsys.a": "./libsys",
    "$(PLATIND)/em44/libend.a": "mach/em22/libend+lib_em44",
}, deps=[".+tools", "lang/cem/libcc.ansi+all_em44", "lang/pc/libpc+all_em44",
         "plat/em44/include+all"])

export(name="all", deps=[".+bootstrap", "lang/basic/lib+all_em44",
                          "lang/fortran/lib+all_em44", "lang/m2/libm2+all_em44",
                          "lang/a68s+all_em44", "lang/occam/lib+all_em44", "util/int+all"])
