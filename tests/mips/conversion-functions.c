/* Separate translation unit: exercise the untyped EM return convention. */
double promote(float value) { return value; }
float narrow(double value) { return value; }
void store_promoted(double* result, float value) { *result = value; }
void store_narrowed(float* result, double value) { *result = value; }
float signed_float(int value) { return value; }
double signed_double(int value) { return value; }
float unsigned_float(unsigned int value) { return value; }
double unsigned_double(unsigned int value) { return value; }
int float_signed(float value) { return value; }
int double_signed(double value) { return value; }
unsigned int float_unsigned(float value) { return value; }
unsigned int double_unsigned(double value) { return value; }
float float_add(float left, float right) { return left + right; }
float float_subtract(float left, float right) { return left - right; }
float float_multiply(float left, float right) { return left * right; }
float float_divide(float left, float right) { return left / right; }
