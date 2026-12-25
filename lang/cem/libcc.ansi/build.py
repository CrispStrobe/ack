from build import PLATS
from build.ab import simplerule, export
from build.ack import ackclibrary, ackcfile
from util.cmisc.build import tabgen

I51_PLATS = {"stc12", "stc15", "stc15w", "stc89", "mcs51"}

# Platforms with a bounded C library: integers only, console output, no files,
# input, heap or time. Everything outside this list is left out of libc.a.
# printf and scanf with float conversions in a library of their own, too
THUMB_PLATS = {"rp2040", "mps2an385", "stm32f1", "stm32f2", "stm32f4", "microbit1"}
BOUNDED_PLATS = {"atmega328p"}
BOUNDED_LIBC = {
    f"./{directory}/{name}"
    for directory, names in {
        "core/ctype": "tolower.c toupper.c",
        "core/errno": "errlist.c perror.c strerror.c",
        "core/printf": "doprnt.c doprnt.h fprintf.c icompute.c itoa.c printf.c"
        " snprintf.c sprintf.c vfprintf.c vfputc.c vprintf.c vsnprintf.c"
        " vsprintf.c",
        "core/setjmp": "setjmp.e",
        "core/stdio": "clearerr.c feof.c ferror.c fputc.c fputs.c fwrite.c"
        " putc.c putchar.c puts.c",
        "core/stdlib": "abs.c atoi.c atol.c bsearch.c div.c labs.c ldiv.c"
        " qsort.c rand.c strtol.c",
        "core/string": "memchr.c memcmp.c memcpy.c memmove.c memset.c strcat.c"
        " strchr.c strcmp.c strcasecmp.c strncasecmp.c strcoll.c strcpy.c"
        " strcspn.c strlen.c strncat.c strncmp.c strncpy.c strpbrk.c strrchr.c"
        " strspn.c strstr.c strtok.c strxfrm.c",
        "sys/exit": "atexit.c atexits.h exit.c",
        "sys/stdio": "fileno.c flushbuf.c stderr.c stdout.c",
    }.items()
    for name in names.split()
} | {".+ctype_tab", ".+ctype_files"}

tabgen(name="ctype_tab", src="./core/ctype/char.tab")

simplerule(
    name="ctype_files",
    ins=["./core/ctype/genfiles"],
    outs=[
        "=isalnum.c",
        "=isalpha.c",
        "=isascii.c",
        "=iscntrl.c",
        "=isdigit.c",
        "=isgraph.c",
        "=islower.c",
        "=isprint.c",
        "=ispunct.c",
        "=isspace.c",
        "=isupper.c",
        "=isxdigit.c",
    ],
    commands=["sh $[ins] $[dir]"],
)


for plat in PLATS:
    # The i51 platforms start C in assembly (head_i51.s): head_ac.e's EM
    # copies main's arguments and costs about 100 bytes of code there.
    # The 6500 platforms need a 6502 C entry of their own (head_65.s).
    if plat == "eater65c02":
        crt_src = "./head_65.s"
    elif plat in I51_PLATS:
        crt_src = "./head_i51.s"
    elif plat == "atmega328p":
        crt_src = "./head_avr.s"
    else:
        crt_src = "./head_ac.e"

    crt = ackcfile(
        name=f"crt_{plat}",
        srcs=[crt_src],
        plat=plat,
        deps=["h"],
    )

    # The i51 platforms have some routines of their own (./i51/): in
    # assembly, and printf's formatter, whose %e %f %g are a member of
    # libfp.a below (else the stub, fltstub.c, from libc.a).
    i51_asm = {
        "./core/string/strcmp.c": "./i51/strcmp.s",
        "./core/setjmp/setjmp.e": "./i51/setjmp.s",
        "./core/printf/doprnt.c": "./i51/doprnt.c",
        "./core/printf/vfputc.c": "./i51/vfputc.s",
        "./sys/stdio/flushbuf.c": "./i51/flushbuf.s",
        "./core/printf/fltpr.c": "./core/printf/fltstub.c",
    } if plat in I51_PLATS else {}

    libc = ackclibrary(
        name=f"lib_{plat}",
        plat=plat,
        srcs=[i51_asm.get(s, s) for s in [
            ".+ctype_tab",
            ".+ctype_files",
            "./core/ctype/tolower.c",
            "./core/ctype/toupper.c",
            "./core/errno/errlist.c",
            "./core/errno/perror.c",
            "./core/errno/strerror.c",
            "./core/locale/localeconv.c",
            "./core/locale/setlocale.c",
            "./core/math/asin.c",
            "./core/math/atan2.c",
            "./core/math/atan.c",
            "./core/math/c99math.c",
            "./core/math/ceil.c",
            "./core/math/exp.c",
            "./core/math/fabs.c",
            "./core/math/floor.c",
            "./core/math/fmod.c",
            "./core/math/frexp.e",
            "./core/math/hugeval.c",
            "./core/math/hypot.c",
            "./core/math/isnan.c",
            "./core/math/ldexp.c",
            "./core/math/localmath.h",
            "./core/math/log10.c",
            "./core/math/log.c",
            "./core/math/modf.e",
            "./core/math/pow.c",
            "./core/math/powl.c",
            "./core/math/sin.c",
            "./core/math/sinh.c",
            "./core/math/sqrt.c",
            "./core/math/tan.c",
            "./core/math/tanh.c",
            "./core/misc/abort.c",
            "./core/misc/assert.c",
            "./core/misc/err.c",
            "./core/misc/getopt.c",
            "./core/misc/raise.c",
            "./core/misc/termcap.c",
            "./core/printf/doprnt.c",
            "./core/printf/doprnt.h",
            "./core/printf/fltpr.c",
            "./core/printf/fprintf.c",
            "./core/printf/icompute.c",
            "./core/printf/itoa.c",
            "./core/printf/printf.c",
            "./core/printf/snprintf.c",
            "./core/printf/sprintf.c",
            "./core/printf/vfprintf.c",
            "./core/printf/vfputc.c",
            "./core/printf/vprintf.c",
            "./core/printf/vsnprintf.c",
            "./core/printf/vsprintf.c",
            "./core/scanf/doscan.c",
            "./core/scanf/doscan.h",
            "./core/scanf/fscanf.c",
            "./core/scanf/scanf.c",
            "./core/scanf/sscanf.c",
            "./core/scanf/vfscanf.c",
            "./core/setjmp/setjmp.e",
            "./core/setjmp/sigmisc.c",
            "./core/stdio/clearerr.c",
            "./core/stdio/feof.c",
            "./core/stdio/ferror.c",
            "./core/stdio/fgetc.c",
            "./core/stdio/fgetpos.c",
            "./core/stdio/fgets.c",
            "./core/stdio/fputc.c",
            "./core/stdio/fputs.c",
            "./core/stdio/fread.c",
            "./core/stdio/fsetpos.c",
            "./core/stdio/fwrite.c",
            "./core/stdio/getc.c",
            "./core/stdio/getchar.c",
            "./core/stdio/gets.c",
            "./core/stdio/getw.c",
            "./core/stdio/putc.c",
            "./core/stdio/putchar.c",
            "./core/stdio/puts.c",
            "./core/stdio/putw.c",
            "./core/stdio/rewind.c",
            "./core/stdlib/abs.c",
            "./core/stdlib/atof.c",
            "./core/stdlib/atoi.c",
            "./core/stdlib/atol.c",
            "./core/stdlib/bsearch.c",
            "./core/stdlib/div.c",
            "./core/stdlib/ecvt.c",
            "./core/stdlib/environ.c",
            "./core/stdlib/ext_comp.c",
            "./core/stdlib/ext_fmt.h",
            "./core/stdlib/getenv.c",
            "./core/stdlib/inttypes.c",
            "./core/stdlib/labs.c",
            "./core/stdlib/ldiv.c",
            "./core/stdlib/mblen.c",
            "./core/stdlib/mbstowcs.c",
            "./core/stdlib/mbtowc.c",
            "./core/stdlib/putenv.c",
            "./core/stdlib/qsort.c",
            "./core/stdlib/rand.c",
            "./core/stdlib/setenv.c",
            "./core/stdlib/strtod.c",
            "./core/stdlib/strtol.c",
            "./core/stdlib/wcstombs.c",
            "./core/stdlib/wctomb.c",
            "./core/string/libgen.c",
            "./core/string/memchr.c",
            "./core/string/memcmp.c",
            "./core/string/memcpy.c",
            "./core/string/memmove.c",
            "./core/string/memset.c",
            "./core/string/strcat.c",
            "./core/string/strchr.c",
            "./core/string/strcmp.c",
            "./core/string/strcasecmp.c",
            "./core/string/strncasecmp.c",
            "./core/string/strcoll.c",
            "./core/string/strcpy.c",
            "./core/string/strcspn.c",
            "./core/string/strdup.c",
            "./core/string/strlen.c",
            "./core/string/strncat.c",
            "./core/string/strncmp.c",
            "./core/string/strncpy.c",
            "./core/string/strpbrk.c",
            "./core/string/strrchr.c",
            "./core/string/strspn.c",
            "./core/string/strstr.c",
            "./core/string/strtok.c",
            "./core/string/strxfrm.c",
            "./core/time/asctime.c",
            "./core/time/ctime.c",
            "./core/time/difftime.c",
            "./core/time/gmtime.c",
            "./core/time/localtime.c",
            "./core/time/loc_time.h",
            "./core/time/misc.c",
            "./core/time/mktime.c",
            "./core/time/strftime.c",
            "./core/time/tzset.c",
            "./sys/exit/atexit.c",
            "./sys/exit/atexits.h",
            "./sys/exit/exit.c",
            "./sys/malloc/calloc.c",
            "./sys/malloc/malloc.c",
            "./sys/malloc/malloc.h",
            "./sys/malloc/realloc.c",
            "./sys/misc/clock.c",
            "./sys/misc/getpass.c",
            "./sys/misc/isatty.c",
            "./sys/misc/mktemp.c",
            "./sys/misc/popen.c",
            "./sys/misc/remove.c",
            "./sys/misc/sleep.c",
            "./sys/misc/system.c",
            "./sys/misc/time.c",
            "./sys/stdio/data.c",
            "./sys/stdio/fclose.c",
            "./sys/stdio/fdopen.c",
            "./sys/stdio/fflush.c",
            "./sys/stdio/fileno.c",
            "./sys/stdio/fillbuf.c",
            "./sys/stdio/flushbuf.c",
            "./sys/stdio/fopen.c",
            "./sys/stdio/freopen.c",
            "./sys/stdio/fseek.c",
            "./sys/stdio/ftell.c",
            "./sys/stdio/setbuf.c",
            "./sys/stdio/setvbuf.c",
            "./sys/stdio/stderr.c",
            "./sys/stdio/stdin.c",
            "./sys/stdio/stdout.c",
            "./sys/stdio/tmpfile.c",
            "./sys/stdio/tmpnam.c",
            "./sys/stdio/ungetc.c",
        ] if plat not in BOUNDED_PLATS or s in BOUNDED_LIBC] + (["./i51/doprnto.s"] if plat in I51_PLATS else []),
        deps=["lang/cem/libcc.ansi/headers"],
    )

    # The i51 platforms build printf/scanf without float conversions
    # (plat/*/include/ack/plat.h). libfp.a, which their descr links ahead
    # of libc.a, holds them: printf's %e %f %g (_doprnt_flt) and the
    # float-capable scanf (_doscan). A program links them when one of its
    # files references those names, as the compiler's -F makes a file
    # that passes a floating value (or pointer) to a variadic function;
    # else libc.a's stub and integer scanf are linked as before.
    fp = {}
    if plat in I51_PLATS:
        fp = {
            f"$(PLATIND)/{plat}/libfp.a": ackclibrary(
                name=f"libfp_{plat}",
                plat=plat,
                srcs=[
                    "./core/printf/doprnt.h",
                    "./i51/fltfmt.s",
                    "./core/scanf/doscan.c",
                    "./core/scanf/doscan.h",
                    "./core/stdlib/ext_fmt.h",
                ],
                cflags=["-DACKCONF_WANT_STDIO_FLOAT=1"],
                deps=["lang/cem/libcc.ansi/headers"],
            )
        }
    elif plat in THUMB_PLATS:
        # The same, with the ordinary formatter: the one with float
        # conversions has the name _doprnt_flt as well, so it is linked
        # instead of the small one from libc.a.
        fp = {
            f"$(PLATIND)/{plat}/libfp.a": ackclibrary(
                name=f"libfp_{plat}",
                plat=plat,
                srcs=[
                    "./core/printf/doprnt.c",
                    "./core/printf/doprnt.h",
                    "./core/printf/llref.c",
                    "./core/printf/doprntll.c",
                    "./core/printf/fltpr.c",
                    "./core/scanf/doscan.c",
                    "./core/scanf/doscan.h",
                    "./core/stdlib/ecvt.c",
                    "./core/stdlib/ext_fmt.h",
                ],
                cflags=["-DFLOAT_LIBRARY"],
                deps=[
                    "lang/cem/libcc.ansi/headers",
                    "./core/printf/doprnt.c",  # doprntll.c includes it
                ],
            )
        }

    suffix = "m" if plat.startswith("em") else "o"
    export(
        name=f"all_{plat}",
        items={
            f"$(PLATIND)/{plat}/libc.a": f".+lib_{plat}",
            f"$(PLATIND)/{plat}/c-ansi.{suffix}": f".+crt_{plat}",
        }
        | fp,
        deps=["./headers+all"],
    )
