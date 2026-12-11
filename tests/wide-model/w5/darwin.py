"""Assembly syntax adapter for the experimental ACK Darwin tooling."""
import re

from run import require


def macho_syntax(text, *, require_page_pairs=True):
    sections = {'.text': '.text', '.rom': '.section __TEXT,__const',
                '.data': '.data', '.bss': '.section __DATA,__bss'}
    data = {'1': 'byte', '2': 'short', '4': 'long', '8': 'quad'}
    text = re.sub(r'^\.sect (\S+)$', lambda m: sections[m[1]], text, flags=re.M)
    text = re.sub(r'^\.extern\b', '.globl', text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.data([1248])\b', lambda m: m[1] + '.' + data[m[2]],
                  text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.align\b', r'\1.balign', text, flags=re.M)
    symbol = r'([_.]\w+)'
    text, pages = re.subn(r'^(adrp x\d+, )' + symbol + '$', r'\1\2@PAGE', text, flags=re.M)
    text, offsets = re.subn(r':lo12:' + symbol, r'\1@PAGEOFF', text)
    require(pages == offsets and (pages > 0 or not require_page_pairs),
            'expected matching page relocation pairs')
    return text
