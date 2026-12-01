from build.ab import Rule, simplerule, export
from build import A68_PLATS


@Rule
def build_plat_libs(self, name, arch, plat, is_em=False):
    export(
        replaces=self,
        items=(
            {f"$(PLATIND)/{plat}/libend.a": f"mach/{arch}/libend+lib_{plat}"}
            | (
                {}
                if is_em
                else {
                    f"$(PLATIND)/{plat}/libem.a": f"mach/{arch}/libem+lib_{plat}"
                }
            )
        ),
        deps=[
            f"lang/cem/libcc.ansi+all_{plat}",
            f"lang/basic/lib+all_{plat}",
            f"lang/fortran/lib+all_{plat}",
            f"lang/m2/libm2+all_{plat}",
            f"lang/pc/libpc+all_{plat}",
        ] + ([f"lang/occam/lib+all_{plat}"]
             if plat in ("linux386", "linux68k", "linuxmips", "linuxppc", "em22", "em44",
                         "osx386", "osxppc", "minix68k", "emvm", "rpi",
                         "msdos86", "msdos386", "mcs51", "stc12", "stc15",
                         "stc89", "stc15w") else [])
          + ([f"lang/a68s+all_{plat}"] if plat in A68_PLATS else []),
    )
