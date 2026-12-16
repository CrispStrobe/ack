#include "FP_types.h"

/* CIF8 uses the same eight-byte stack slot for its input and result. */
void soft_cif8(short* slots)
{
    EXTEND value;
    long source = slots[0] == 2 ? slots[1] : *(long*)(slots + 1);

    value.sign = source < 0;
    value.exp = 31;
    value.m1 = value.sign ? 0UL - (unsigned long)source : (unsigned long)source;
    value.m2 = 0;
    nrm_ext(&value);
    compact(&value, (unsigned long*)slots, 8);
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
