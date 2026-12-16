"""Assembly syntax adapter for the experimental ACK Darwin tooling."""
from collections import Counter
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

LIBC = {b'_strlen': 'strlen.o', b'_memcpy': 'memcpy.o',
        b'_memmove': 'memmove.o', b'_memcmp': 'memcmp.o', b'_puts': 'puts.o',
        b'_fputc': 'fputc.o', b'_fputs': 'fputs.o', b'_ferror': 'ferror.o',
        b'_clearerr': 'clearerr.o', b'___stdout': 'stdout.o',
        b'___stderr': 'stderr.o', b'___flushbuf': 'flushbuf.o',
        b'_printf': 'printf.o', b'_fprintf': 'fprintf.o', b'_vfprintf': 'vfprintf.o',
        b'_snprintf': 'snprintf.o', b'_vsnprintf': 'vsnprintf.o',
        b'__doprnt_put': 'doprnt.o', b'__vfprintf': 'doprnt.o',
        b'__i_compute': 'icompute.o', b'__ll_compute': 'icompute.o',
        b'__f_print_decimal': 'float_format.o', b'_strtod': 'float_scan.o',
        b'__vfprintf_putc': 'vfputc.o', b'__vfprintf_stream': 'vfputc.o',
        b'_fgetc': 'fgetc.o', b'_getchar': 'getchar.o', b'_feof': 'feof.o',
        b'___stdin': 'stdin.o', b'___fillbuf': 'fillbuf.o',
        b'_fgets': 'fgets.o', b'_fread': 'fread.o', b'_fwrite': 'fwrite.o',
        b'_fopen': 'fopen.o', b'_fclose': 'fclose.o', b'_fflush': 'fflush.o',
        b'___iotab': 'data.o', b'_fseek': 'fseek.o', b'_ftell': 'ftell.o',
        b'_fgetpos': 'fgetpos.o', b'_fsetpos': 'fsetpos.o', b'_rewind': 'rewind.o',
        b'_ungetc': 'ungetc.o', b'_scanf': 'scanf.o', b'_fscanf': 'fscanf.o',
        b'_vfscanf': 'vfscanf.o', b'_sscanf': 'sscanf.o', b'__doscan': 'doscan.o',
        b'__doscan_get': 'doscan.o', b'__doscan_unget': 'doscan.o',
        b'_strtol': 'strtol.o', b'_strtoul': 'strtol.o',
        b'_strtoll': 'strtol.o', b'_strtoull': 'strtol.o',
        b'___ctype': 'ctype_tab.o', b'_errno': 'errno.o',
        b'_getenv': 'getenv.o', b'__findenv': 'getenv.o', b'_strncmp': 'strncmp.o',
        b'_exit': 'exit.o', b'_atexit': 'atexit.o',
        b'___exit_atexit': 'exit.o', b'___exit_stdio': 'exit.o',
        b'_setvbuf': 'setvbuf.o', b'___register_stdio_cleanup': 'fflush.o',
        b'_qsort': 'qsort.o', b'_bsearch': 'bsearch.o', b'_tolower': 'tolower.o',
        b'_strcasecmp': 'strcasecmp.o', b'_strncasecmp': 'strncasecmp.o',
        b'_memchr': 'memchr.o', b'_memset': 'memset.o', b'_strcat': 'strcat.o',
        b'_strchr': 'strchr.o', b'_strcmp': 'strcmp.o', b'_strcpy': 'strcpy.o',
        b'_strcspn': 'strcspn.o', b'_strdup': 'strdup.o', b'_strncat': 'strncat.o',
        b'_strncpy': 'strncpy.o', b'_strpbrk': 'strpbrk.o', b'_strrchr': 'strrchr.o',
        b'_strspn': 'strspn.o', b'_strstr': 'strstr.o', b'_strtok': 'strtok.o',
        b'_strcoll': 'strcoll.o', b'_strxfrm': 'strxfrm.o',
        b'_setlocale': 'setlocale.o', b'_localeconv': 'localeconv.o', b'__lc': 'setlocale.o',
        b'_strerror': 'strerror.o', b'_perror': 'perror.o',
        b'__sys_errlist': 'errlist.o', b'__sys_nerr': 'errlist.o'}
FILE_BRIDGES = {b'_ack_darwin_open', b'_ack_darwin_close'}
FILE_IMPORTS = {b'_open', b'_close'}
HEAP_IMPORTS = {b'_malloc', b'_calloc', b'_realloc', b'_free'}
HEAP_BRIDGES = {b'_ack_darwin' + symbol for symbol in HEAP_IMPORTS}
FLOAT_BRIDGES = {b'_ack_darwin_format_float', b'_ack_darwin_strtod'}
FLOAT_IMPORTS = {b'_snprintf_l', b'_strtod_l', b'_newlocale', b'_freelocale', b'___error',
                 b'___stack_chk_fail', b'___stack_chk_guard'}
PRIVATE_BRIDGES = FILE_BRIDGES | HEAP_BRIDGES | FLOAT_BRIDGES | {b'_w5_darwin_write', b'_ack_darwin_read', b'_ack_darwin_lseek',
                                 b'_ack_darwin_exit'}
STARTUP_SYMBOLS = {b'_ack_environ'}


def scan_symbols(obj, defined, undefined):
    symbols = subprocess.check_output(['/usr/bin/nm', '-g', '-P', obj])
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) >= 2:
            (undefined if fields[1] == b'U' else defined).add(fields[0])


def macho_syntax(text, *, require_page_pairs=True):
    # MCG lowers switches to branches. Omit a descriptor only if it is an
    # isolated private ROM fragment with no remaining symbolic references.
    # Never repad the entries: EM sparse descriptors pack word/pointer pairs.
    marker = r'^// ACK lowered switch: (\.D\d+)\n'
    lowered = set(re.findall(marker, text, flags=re.M))
    text = re.sub(marker, '', text, flags=re.M)
    if lowered:
        fragment = (r'^\.sect \.rom\n[\t ]+\.align [48]\n(\.D\d+):\n'
                    r'(?:[\t ]+\.(?:align [48]|data[48] -?0x[0-9a-f]+|'
                    r'data8 \.[\w.]+_I\d+\+0)\n)+'
                    r'(?=(?:\n|\.extern [\w.$]+\n)*\.sect )')
        # Count exact tokens (so .D1 does not match .D10). A declaration,
        # address-taking expression or alias keeps the original bytes.
        uses = Counter(re.findall(r'(?<![\w.$])\.D\d+(?![\w.$])', text))
        text = re.sub(fragment, lambda m: '' if m[1] in lowered and uses[m[1]] == 1
                      else m[0], text, flags=re.M)
    # Other EM ROM can contain pointers. dyld may
    # rebase these constants, so don't place them in executable __TEXT.
    sections = {'.text': '.text', '.rom': '.section __DATA_CONST,__const',
                '.data': '.data', '.bss': '.section __DATA,__bss'}
    data = {'1': 'byte', '2': 'short', '4': 'long', '8': 'quad'}
    text = re.sub(r'^\.sect (\S+)$', lambda m: sections[m[1]], text, flags=re.M)
    text = re.sub(r'^\.extern\b', '.globl', text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.data([1248])\b', lambda m: m[1] + '.' + data[m[2]],
                  text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.dataf([48]) "([^"\n]+)"$',
                  lambda m: m[1] + ('.float ' if m[2] == '4' else '.double ') + m[3],
                  text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.align\b', r'\1.balign', text, flags=re.M)
    symbol = r'([_.]\w+)'
    text, pages = re.subn(r'^(adrp x\d+, )' + symbol + '$', r'\1\2@PAGE', text, flags=re.M)
    text, offsets = re.subn(r':lo12:' + symbol, r'\1@PAGEOFF', text)
    if pages != offsets or (not pages and require_page_pairs):
        raise ValueError('expected matching page relocation pairs')
    return text


def main(mode, output, *inputs):
    if platform.system() != 'Darwin':
        raise ValueError('Mach-O assembly and linking require macOS and Apple developer tools')
    clang = ['/usr/bin/clang', '-arch', 'arm64']
    output = Path(output).absolute()
    with tempfile.TemporaryDirectory(prefix='.ack-osxarm64-', dir=output.parent) as temp:
        tmp = Path(temp)
        result = tmp / 'output'
        if mode == 'assemble' and len(inputs) == 1:
            source = tmp / 'input.s'
            source.write_text(macho_syntax(Path(inputs[0]).read_text(), require_page_pairs=False))
            subprocess.run([*clang, '-c', source, '-o', result], check=True)
        elif mode == 'link' and inputs:
            here = Path(__file__).resolve().parent
            # A private-ABI caller must not reference or replace native
            # symbols reserved for the fixed-signature bridges.
            defined, undefined = set(), set()
            for obj in inputs:
                scan_symbols(obj, defined, undefined)
            if b'_write' in defined | undefined:
                raise ValueError('use w5_darwin_write, not native write, with the ACK ABI')
            if b'_read' in defined | undefined:
                raise ValueError('native read does not use the ACK ABI; use ACK stdio')
            if reserved := (FILE_IMPORTS | HEAP_IMPORTS | FLOAT_IMPORTS | FLOAT_BRIDGES |
                            {b'_lseek', b'__exit', b'_ack_host_format_float', b'_ack_host_strtod'}) & (defined | undefined):
                check_imports(reserved)
            runtime = []
            while needed := undefined - defined - PRIVATE_BRIDGES - STARTUP_SYMBOLS:
                check_imports(needed - LIBC.keys())
                symbol = min(needed)
                obj = here / 'libc' / LIBC[symbol]
                scan_symbols(obj, defined, undefined)
                if symbol not in defined:
                    raise ValueError(f'{obj} does not define {symbol!r}')
                runtime.append(obj)
            input_bridge = b'_ack_darwin_read' in undefined - defined
            native_imports = {b'_write', b'dyld_stub_binder'}
            if input_bridge:
                runtime.append(here / 'read-darwin.S')
                native_imports.add(b'_read')
            if FILE_BRIDGES & (undefined - defined):
                runtime.extend([here / 'file-darwin.S', here / 'file-host.c'])
                native_imports |= FILE_IMPORTS
            if HEAP_BRIDGES & (undefined - defined):
                runtime.append(here / 'heap-darwin.S')
                native_imports |= HEAP_IMPORTS
            if FLOAT_BRIDGES & (undefined - defined):
                runtime.extend([here / 'float-darwin.S', here / 'float-host.c'])
                native_imports |= FLOAT_IMPORTS
            if b'_ack_darwin_lseek' in undefined - defined:
                runtime.append(here / 'seek-darwin.S')
                native_imports.add(b'_lseek')
            if b'_ack_darwin_exit' in undefined - defined:
                runtime.append(here / 'exit-darwin.S')
                native_imports.add(b'__exit')
            startup_flags = ['-DACK_RUN_EXIT'] if here / 'libc/exit.o' in runtime else []
            subprocess.run([*clang, *startup_flags, '-Wl,-no_fixup_chains', here / 'start-darwin.S',
                            here / 'write-darwin.S', *inputs, *runtime, '-o', result], check=True)
            imports = set(subprocess.check_output(['/usr/bin/nm', '-u', result]).splitlines())
            check_imports(imports - native_imports)
            subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', result], check=True)
            subprocess.run(['/usr/bin/codesign', '--verify', '--strict', result], check=True)
        else:
            raise ValueError('expected assemble OUTPUT INPUT or link OUTPUT INPUT...')
        result.replace(output)


def check_imports(unsupported):
    if unsupported:
        names = b', '.join(sorted(unsupported)).decode(errors='replace')
        raise ValueError(f'no ACK ABI bridge for: {names}')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except (TypeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f'osxarm64: {exc}')
