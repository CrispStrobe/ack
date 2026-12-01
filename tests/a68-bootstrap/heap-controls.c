#include <stdio.h>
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
    _c68new(32, &a);
    _c68new(64, &b);
    _c68new(96, &c);
    if (argc > 1) {
        switch (argv[1][0]) {
            case 'd': saved = b; _c68dis(64, &b); _c68dis(64, &saved); break;
            case 'i': saved = (char *)b + 1; _c68dis(64, &saved); break;
            case 'o': saved = &outside; _c68dis(4, &saved); break;
            case 's': _c68dis(512, &b); break;
            case 'e': _c68new(600, &d); break;
        }
        puts("FAIL expected heap trap");
        return 1;
    }
    saved = b;
    _c68dis(64, &b);
    if (b != NULL) return 2;
    _c68new(64, &d);
    if (d != saved) return 3;
    saved = a;
    _c68dis(32, &a);
    _c68dis(64, &d);
    _c68new(96, &a);
    if (a != saved) return 4;
    _c68dis(96, &c);
    _c68dis(96, &a);
    _c68new(192, &b);
    if (b != saved) return 5;
    _c68dis(192, &b);
    for (i = 0; i < 1000; ++i) {
        _c68new(128, &a);
        ((int *)a)[0] = i;
        ((int *)a)[31] = -i;
        if (((int *)a)[0] != i || ((int *)a)[31] != -i) return 6;
        _c68dis(128, &a);
    }
    _c68new(0, &a);
    if (!a) return 7;
    _c68dis(0, &a);
    puts("A68 heap OK");
    return 0;
}
