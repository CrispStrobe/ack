/* Header-free: ACK's -V C model override does not change CPP's macros. */
#ifdef POINTER_BYTES
typedef char pointer_size_check[sizeof(int *) == POINTER_BYTES ? 1 : -1];
#endif
#ifndef SLOT_INDEX
#define SLOT_INDEX 1
#endif

int first = 19;
int second = 42;
int *slots[2] = { &first, &second };
int **base_global = slots;

static int choose(int tag, int **base, int tail)
{
#ifdef DYNAMIC_INDEX
    return tag + **(base + tail);
#else
    return tag + **(base + SLOT_INDEX) + tail;
#endif
}

int entry(void)
{
#ifdef DYNAMIC_INDEX
    return choose(3, base_global, SLOT_INDEX);
#else
    return choose(3, base_global, 5);
#endif
}
