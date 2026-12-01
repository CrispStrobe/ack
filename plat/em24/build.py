from build.ab import export

export(name="tools", items={"$(PLATIND)/descr/em24": "./descr"},
       deps=["util/ass+all"])

# The Algol frontend is built from these libraries, before its own runtime.
export(name="bootstrap", items={
    "$(PLATIND)/em24/libsys.a": "./libsys",
    "$(PLATIND)/em24/libend.a": "mach/em22/libend+lib_em24",
}, deps=[".+tools", "lang/cem/libcc.ansi+all_em24", "lang/pc/libpc+all_em24",
         "plat/em24/include+all"])

export(name="all", deps=[".+bootstrap", "lang/basic/lib+all_em24",
                          "lang/fortran/lib+all_em24", "lang/m2/libm2+all_em24",
                          "lang/a68s+all_em24", "lang/occam/lib+all_em24", "util/int+all"])
