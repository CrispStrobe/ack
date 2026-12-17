#include "FP_types.h"

static void integer_to_binary64(short* slots, unsigned long magnitude, int sign)
{
    EXTEND value;

    value.sign = sign;
    value.exp = 31;
    value.m1 = magnitude;
    value.m2 = 0;
    nrm_ext(&value);
    compact(&value, (unsigned long*)slots, 8);
}

/* Both operations use the same eight-byte stack slot for input and result. */
void soft_cif8(short* slots)
{
    long source = slots[0] == 2 ? slots[1] : *(long*)(slots + 1);
    integer_to_binary64(slots, source < 0 ? 0UL - (unsigned long)source : (unsigned long)source,
        source < 0);
}

void soft_cuf8(short* slots)
{
    unsigned long source = slots[0] == 2 ? (unsigned short)slots[1] : *(unsigned long*)(slots + 1);
    integer_to_binary64(slots, source, 0);
}

void soft_cfi(short* slots)
{
    short destination_size = slots[0];
    short source_size = slots[1];
    unsigned long* words = (unsigned long*)(slots + 2);
    DOUBLE source;
    char* destination;
    long result;

    source.d[0] = words[0];
    source.d[1] = source_size == 8 ? words[1] : 0;
    result = cfi(destination_size, source_size, source);
    /* The caller drops all but the last destination_size bytes. */
    destination = (char*)words + source_size - destination_size;
    if (destination_size == 2)
        *(short*)destination = (short)result;
    else
        *(long*)destination = result;
}

void soft_fef8(struct fef8_returns* result, DOUBLE* source)
{
    /* The destination can overlap the source stack slot. Pass the input by value. */
    fef8(result, *source);
}
