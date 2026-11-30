#include <stdio.h>
#include "flt_arith.h"
static int failures;
static void ck(const char *name, int ok) { printf("%s: %s\n", name, ok ? "PASS" : "FAIL"); failures += !ok; }
int main(void) {
 flt_arith pz, nz, one, inf, nan, r;
 flt_str2flt("0.0", &pz); flt_str2flt("-0.0", &nz); flt_str2flt("1.0", &one);
 flt_add(&pz,&nz,&r); ck("plus-zero plus minus-zero is plus-zero", r.flt_sign == 0);
 flt_sub(&nz,&pz,&r); ck("minus-zero minus plus-zero is minus-zero", r.flt_sign == 1);
 flt_div(&nz,&one,&r); ck("minus-zero divided by one retains sign", r.flt_sign == 1);
 flt_str2flt("-1e-5000",&r); ck("negative underflow retains sign", r.flt_sign == 1);
 flt_str2flt("-1e-400",&r); flt_rnd(&r,53,-1022); ck("target underflow retains sign", r.flt_sign == 1);
 flt_div(&one,&pz,&r); ck("division by zero returns explicit infinity", r.flt_exp == -32768 && r.flt_mantissa.flt_h_32 == 0 && r.flt_mantissa.flt_l_32 == 0);
 flt_div(&pz,&pz,&r); ck("zero divided by zero returns explicit NaN", r.flt_exp == -32768 && r.flt_mantissa.flt_h_32 != 0);
 flt_str2flt("inf",&inf); ck("infinity interchange accepted", flt_status == 0 && inf.flt_exp == -32768);
 flt_str2flt("nan",&nan); ck("NaN interchange accepted", flt_status == 0 && nan.flt_exp == -32768);
 printf("baseline failures: %d of 9\n",failures); return failures ? 1 : 0;
}
