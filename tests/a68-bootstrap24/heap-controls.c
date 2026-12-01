#include <stdio.h>
#include <stdint.h>
#include "pc.h"

extern void _c68new(int, void **);
extern void _c68dis(int, void **);

int main(int argc, char **argv)
{
    void *a, *b, *c, *d, *saved;
    int i, outside;

    _pargv = argv;
    _pargc = argc;
    _sig(_catch);
    _c68new(30, &a);
    _c68new(60, &b);
    _c68new(90, &c);
    if (argc > 1) {
        switch (argv[1][0]) {
            case 'd': saved = b; _c68dis(60, &b); _c68dis(60, &saved); break;
            case 'i': saved = (char *)b + 1; _c68dis(60, &saved); break;
            case 'o': saved = &outside; _c68dis(4, &saved); break;
            case 's': _c68dis(512, &b); break;
            case 'e': _c68new(600, &d); break;
        }
        puts("FAIL expected heap trap");
        return 1;
    }
    saved = b;
    _c68dis(60, &b);
    if (b != NULL) return 2;
    _c68new(60, &d);
    if (d != saved) return 3;
    saved = a;
    _c68dis(30, &a);
    _c68dis(60, &d);
    _c68new(90, &a);
    if (a != saved) return 4;
    _c68dis(90, &c);
    _c68dis(90, &a);
    _c68new(180, &b);
    if (b != saved) return 5;
    _c68dis(180, &b);
    for (i = 0; i < 1000; ++i) {
        _c68new(120, &a);
        ((int *)a)[0] = i;
        ((int *)a)[31] = -i;
        if (((int *)a)[0] != i || ((int *)a)[31] != -i) return 6;
        _c68dis(120, &a);
    }
    _c68new(0, &a);
    if (!a) return 7;
    _c68dis(0, &a);
#ifdef WIDE_HEAP_TEST
    {
        void *large[5];
        int j;
        uintptr_t first;
        for (j = 0; j < 5; ++j) {
            _c68new(32760, &large[j]);
            ((unsigned char *)large[j])[0] = j + 3;
            ((unsigned char *)large[j])[32759] = j + 13;
        }
        first = (uintptr_t)large[0];
        if ((uintptr_t)large[4] - first <= 65535UL) return 8;
        for (j = 0; j < 5; ++j)
            if (((unsigned char *)large[j])[0] != j + 3 ||
                ((unsigned char *)large[j])[32759] != j + 13) return 9;
        for (j = 0; j < 5; ++j) _c68dis(32760, &large[j]);
        /* Adjacent free extents larger than an unsigned word remain separate,
         * preventing a coalesced-size wrap while still allowing full reuse. */
        for (j = 0; j < 5; ++j) _c68new(32760, &large[j]);
        for (j = 0; j < 5; ++j) _c68dis(32760, &large[j]);
    }
#endif
    puts("A68 EM24 heap OK");
    return 0;
}
