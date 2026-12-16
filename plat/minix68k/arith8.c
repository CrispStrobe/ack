#include "FP_types.h"

static void binary(DOUBLE* left, DOUBLE* right, void (*operation)(EXTEND*, EXTEND*))
{
    EXTEND first, second;

    extend(left->d, &first, sizeof(DOUBLE));
    extend(right->d, &second, sizeof(DOUBLE));
    operation(&first, &second);
    compact(&first, left->d, sizeof(DOUBLE));
}

void soft_adf8(DOUBLE* left, DOUBLE* right)
{
    binary(left, right, add_ext);
}

void soft_sbf8(DOUBLE* left, DOUBLE* right)
{
    binary(left, right, sub_ext);
}

void soft_mlf8(DOUBLE* left, DOUBLE* right)
{
    binary(left, right, mul_ext);
}

void soft_dvf8(DOUBLE* left, DOUBLE* right)
{
    binary(left, right, div_ext);
}

int soft_cmf8(DOUBLE* left, DOUBLE* right)
{
    return cmf8(*right, *left);
}
