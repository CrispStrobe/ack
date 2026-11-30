/* IEEE binary32/binary64 constants, signed zero and unordered comparisons.
 *
 * Run through ACK on linux386 and linux68k, at default optimization and -O6.
 * Static bit patterns are independent of the runtime arithmetic under test.
 * Runtime comparison expectations use integer ranks and explicit unordered
 * categories. Volatile operands and counted accessor calls prevent constant
 * folding and detect repeated or incorrectly skipped operand evaluation.
 *
 * A host sanity run may define ACK_TEST_NATIVE. Only the ACK-specific sign
 * and payload policy for folded NaN arithmetic is then relaxed to quiet-NaN
 * classification. It is not a substitute for either target execution.
 */

#include <math.h>
#include <stdio.h>

typedef char infinity_is_float[sizeof(INFINITY) == sizeof(float) ? 1 : -1];
typedef char nan_is_float[sizeof(NAN) == sizeof(float) ? 1 : -1];

union double_bits { double value; unsigned long long bits; };
union float_bits { float value; unsigned int bits; };

static unsigned long checked;
static unsigned int failures;
static volatile int left_reads, right_reads;

#define D(name, value, bits) { name, value, bits, 0 }
#define DN(name, value, bits) { name, value, bits, 1 }
static struct {
    const char *name;
    double value;
    unsigned long long bits;
    int nan_arithmetic;
} static_double[] = {
    D("positive infinity", INFINITY, 0x7ff0000000000000ULL),
    D("negative infinity", -INFINITY, 0xfff0000000000000ULL),
    D("quiet NaN", NAN, 0x7ff8000000000000ULL),
    D("negative quiet NaN", -NAN, 0xfff8000000000000ULL),
    DN("zero divided by zero", 0.0 / 0.0, 0x7ff8000000000000ULL),
    DN("infinity minus infinity", INFINITY - INFINITY, 0x7ff8000000000000ULL),
    DN("opposite infinity sum", INFINITY + -INFINITY, 0x7ff8000000000000ULL),
    DN("infinity times zero", INFINITY * 0.0, 0x7ff8000000000000ULL),
    DN("zero times infinity", 0.0 * INFINITY, 0x7ff8000000000000ULL),
    DN("infinity divided by infinity", INFINITY / INFINITY, 0x7ff8000000000000ULL),
    DN("NaN plus finite", NAN + 1.0, 0x7ff8000000000000ULL),
    DN("negative NaN propagation", -NAN * 1.0, 0xfff8000000000000ULL),
    DN("finite divided by NaN", 1.0 / NAN, 0x7ff8000000000000ULL),
    DN("NaN plus infinity", NAN + INFINITY, 0x7ff8000000000000ULL),
    D("positive zero", 0.0, 0x0000000000000000ULL),
    D("negative zero", -0.0, 0x8000000000000000ULL),
    D("double negated zero", -(-0.0), 0x0000000000000000ULL),
    D("positive plus positive zero", 0.0 + 0.0, 0x0000000000000000ULL),
    D("positive plus negative zero", 0.0 + -0.0, 0x0000000000000000ULL),
    D("negative plus positive zero", -0.0 + 0.0, 0x0000000000000000ULL),
    D("negative plus negative zero", -0.0 + -0.0, 0x8000000000000000ULL),
    D("positive minus positive zero", 0.0 - 0.0, 0x0000000000000000ULL),
    D("positive minus negative zero", 0.0 - -0.0, 0x0000000000000000ULL),
    D("negative minus positive zero", -0.0 - 0.0, 0x8000000000000000ULL),
    D("negative minus negative zero", -0.0 - -0.0, 0x0000000000000000ULL),
    D("negative zero times positive", -0.0 * 2.0, 0x8000000000000000ULL),
    D("negative zero times negative", -0.0 * -2.0, 0x0000000000000000ULL),
    D("positive zero times negative", 0.0 * -2.0, 0x8000000000000000ULL),
    D("two negative zeros multiplied", -0.0 * -0.0, 0x0000000000000000ULL),
    D("mixed zeros multiplied", -0.0 * 0.0, 0x8000000000000000ULL),
    D("negative zero divided by positive", -0.0 / 2.0, 0x8000000000000000ULL),
    D("negative zero divided by negative", -0.0 / -2.0, 0x0000000000000000ULL),
    D("positive zero divided by negative", 0.0 / -2.0, 0x8000000000000000ULL),
    D("finite divided by negative infinity", 1.0 / -INFINITY, 0x8000000000000000ULL),
    D("negative divided by infinity", -1.0 / INFINITY, 0x8000000000000000ULL),
    D("positive divided by positive zero", 1.0 / 0.0, 0x7ff0000000000000ULL),
    D("positive divided by negative zero", 1.0 / -0.0, 0xfff0000000000000ULL),
    D("negative divided by positive zero", -1.0 / 0.0, 0xfff0000000000000ULL),
    D("negative divided by negative zero", -1.0 / -0.0, 0x7ff0000000000000ULL),
    D("negative decimal target underflow", -1.0e-400, 0x8000000000000000ULL),
    D("negative decimal internal underflow", -1.0e-99999, 0x8000000000000000ULL),
    D("negative arithmetic underflow", -1.0e-300 * 1.0e-100, 0x8000000000000000ULL),
    D("negative zero widened", (double)-0.0f, 0x8000000000000000ULL),
    D("negative zero narrowed then widened", (double)(float)-0.0, 0x8000000000000000ULL),
    D("negative underflow narrowed then widened", (double)(float)-1.0e-300, 0x8000000000000000ULL),
    D("overflowed float literal widened", (double)1.0e39f, 0x7ff0000000000000ULL),
    D("narrowing overflow then widening", (double)(float)1.0e300, 0x7ff0000000000000ULL),
    D("negative narrowing overflow", (double)(float)-1.0e300, 0xfff0000000000000ULL),
    D("widened infinity stays infinite", (double)1.0e39f - 1.0e39, 0x7ff0000000000000ULL),
    DN("widened overflow times zero", (double)1.0e39f * 0.0, 0x7ff8000000000000ULL),
    DN("narrowed overflow times zero", (double)(float)1.0e300 * 0.0, 0x7ff8000000000000ULL),
    D("binary32 overflow midpoint widened", (double)3.40282356779733661637539395458142568448e38f, 0x7ff0000000000000ULL),
    D("largest finite binary32 widened", (double)3.40282346638528859811704183484516925440e38f, 0x47efffffe0000000ULL),
    D("smallest binary32 subnormal widened", (double)1.4012984643248170709237295832899161312802619418765e-45f, 0x36a0000000000000ULL)
};

#define F(name, value, bits) { name, value, bits, 0 }
#define FN(name, value, bits) { name, value, bits, 1 }
static struct {
    const char *name;
    float value;
    unsigned int bits;
    int nan_arithmetic;
} static_float[] = {
    F("positive infinity", INFINITY, 0x7f800000U),
    F("negative infinity", -INFINITY, 0xff800000U),
    F("quiet NaN", NAN, 0x7fc00000U),
    F("negative quiet NaN", -NAN, 0xffc00000U),
    FN("zero divided by zero", 0.0f / 0.0f, 0x7fc00000U),
    FN("infinity minus infinity", INFINITY - INFINITY, 0x7fc00000U),
    FN("infinity times zero", INFINITY * 0.0f, 0x7fc00000U),
    FN("negative NaN propagation", -NAN + 1.0f, 0xffc00000U),
    F("positive zero", 0.0f, 0x00000000U),
    F("negative zero", -0.0f, 0x80000000U),
    F("double negated zero", -(-0.0f), 0x00000000U),
    F("negative plus positive zero", -0.0f + 0.0f, 0x00000000U),
    F("negative plus negative zero", -0.0f + -0.0f, 0x80000000U),
    F("negative minus positive zero", -0.0f - 0.0f, 0x80000000U),
    F("negative minus negative zero", -0.0f - -0.0f, 0x00000000U),
    F("negative zero times positive", -0.0f * 2.0f, 0x80000000U),
    F("negative zero divided by negative", -0.0f / -2.0f, 0x00000000U),
    F("positive divided by negative zero", 1.0f / -0.0f, 0xff800000U),
    F("negative divided by infinity", -1.0f / INFINITY, 0x80000000U),
    F("negative literal below half subnormal", -7.0e-46f, 0x80000000U),
    F("negative literal above half subnormal", -7.1e-46f, 0x80000001U),
    F("negative double narrowed to zero", (float)-1.0e-300, 0x80000000U),
    F("negative zero narrowed", (float)-0.0, 0x80000000U),
    F("double overflow narrowed", (float)1.0e300, 0x7f800000U),
    F("negative double overflow narrowed", (float)-1.0e300, 0xff800000U),
    F("overflowing float literal", 1.0e39f, 0x7f800000U),
    FN("overflowed float times zero", 1.0e39f * 0.0f, 0x7fc00000U)
};

static struct { const char *name; int value, expected; } static_predicate[] = {
    { "NaN less", NAN < 1.0, 0 },
    { "NaN less equal", NAN <= 1.0, 0 },
    { "NaN greater", NAN > 1.0, 0 },
    { "NaN greater equal", NAN >= 1.0, 0 },
    { "NaN equal", NAN == 1.0, 0 },
    { "NaN not equal", NAN != 1.0, 1 },
    { "less NaN", 1.0 < NAN, 0 },
    { "less equal NaN", 1.0 <= NAN, 0 },
    { "greater NaN", 1.0 > NAN, 0 },
    { "greater equal NaN", 1.0 >= NAN, 0 },
    { "equal NaN", 1.0 == NAN, 0 },
    { "not equal NaN", 1.0 != NAN, 1 },
    { "NaN self equal", NAN == NAN, 0 },
    { "NaN self not equal", NAN != NAN, 1 },
    { "negative NaN ordered", -NAN >= -INFINITY, 0 },
    { "zero signs equal", -0.0 == 0.0, 1 },
    { "equal infinities", INFINITY == INFINITY, 1 },
    { "opposite infinities ordered", -INFINITY < INFINITY, 1 },
    { "positive NaN true", NAN ? 7 : 9, 7 },
    { "negative NaN true", -NAN ? 7 : 9, 7 },
    { "not NaN", !NAN, 0 },
    { "double not NaN", !!NAN, 1 },
    { "negative zero false", -0.0 ? 7 : 9, 9 },
    { "not negative zero", !-0.0, 1 },
    { "positive infinity true", INFINITY ? 7 : 9, 7 },
    { "negative infinity true", -INFINITY ? 7 : 9, 7 },
    { "NaN short circuit or", NAN || (int)INFINITY, 1 },
    { "zero short circuit and", -0.0 && (int)NAN, 0 },
    { "unselected special integer cast", 0 ? (int)NAN : 37, 37 }
};

enum { LT, LE, GT, GE, EQ, NE, PREDICATES };
static const char *predicate_name[] = { "<", "<=", ">", ">=", "==", "!=" };
static const int rank[] = { 0, 1, 2, 2, 3, 4, 0, 0 };
static const int truth[] = { 1, 1, 0, 0, 1, 1, 1, 1 };
static volatile double double_value[] = { -INFINITY, -1.0, -0.0, 0.0, 1.0, INFINITY, NAN, -NAN };
static volatile float float_value[] = { -INFINITY, -1.0f, -0.0f, 0.0f, 1.0f, INFINITY, NAN, -NAN };

static int quiet_double(unsigned long long bits)
{
    return (bits & 0x7ff8000000000000ULL) == 0x7ff8000000000000ULL;
}

static int quiet_float(unsigned int bits)
{
    return (bits & 0x7fc00000U) == 0x7fc00000U;
}

static void check_double(const char *name, double value, unsigned long long expected, int nan_arithmetic)
{
    union double_bits actual;
    int pass;
    actual.value = value;
    pass = actual.bits == expected;
#ifdef ACK_TEST_NATIVE
    if (nan_arithmetic) pass = quiet_double(actual.bits);
#else
    (void)nan_arithmetic;
#endif
    checked++;
    if (!pass) {
        failures++;
        printf("FAIL binary64 %s: expected %016llx, got %016llx\n", name, expected, actual.bits);
    }
}

static void check_float(const char *name, float value, unsigned int expected, int nan_arithmetic)
{
    union float_bits actual;
    int pass;
    actual.value = value;
    pass = actual.bits == expected;
#ifdef ACK_TEST_NATIVE
    if (nan_arithmetic) pass = quiet_float(actual.bits);
#else
    (void)nan_arithmetic;
#endif
    checked++;
    if (!pass) {
        failures++;
        printf("FAIL binary32 %s: expected %08lx, got %08lx\n", name,
               (unsigned long)expected, (unsigned long)actual.bits);
    }
}

/* Generate separate binary32/binary64 operations without promoting floats
 * into double parameters before the comparison under examination. */
#define DEFINE_RUNTIME(tag, type, values) \
static type left_##tag(int i) { ++left_reads; return values[i]; } \
static type right_##tag(int i) { ++right_reads; return values[i]; } \
static int value_##tag(int op, int i, int j) \
{ \
    switch (op) { \
    case LT: return left_##tag(i) < right_##tag(j); \
    case LE: return left_##tag(i) <= right_##tag(j); \
    case GT: return left_##tag(i) > right_##tag(j); \
    case GE: return left_##tag(i) >= right_##tag(j); \
    case EQ: return left_##tag(i) == right_##tag(j); \
    default: return left_##tag(i) != right_##tag(j); \
    } \
} \
static int branch_##tag(int op, int i, int j) \
{ \
    switch (op) { \
    case LT: if (left_##tag(i) < right_##tag(j)) return 1; break; \
    case LE: if (left_##tag(i) <= right_##tag(j)) return 1; break; \
    case GT: if (left_##tag(i) > right_##tag(j)) return 1; break; \
    case GE: if (left_##tag(i) >= right_##tag(j)) return 1; break; \
    case EQ: if (left_##tag(i) == right_##tag(j)) return 1; break; \
    default: if (left_##tag(i) != right_##tag(j)) return 1; break; \
    } \
    return 0; \
} \
static int truth_##tag(int context, int i) \
{ \
    switch (context) { \
    case 0: return !!left_##tag(i); \
    case 1: if (left_##tag(i)) return 1; return 0; \
    case 2: return !left_##tag(i); \
    default: if (!left_##tag(i)) return 1; return 0; \
    } \
} \
static int logical_##tag(int context, int i, int j) \
{ \
    switch (context) { \
    case 0: return left_##tag(i) && right_##tag(j); \
    case 1: if (left_##tag(i) && right_##tag(j)) return 1; return 0; \
    case 2: return left_##tag(i) || right_##tag(j); \
    default: if (left_##tag(i) || right_##tag(j)) return 1; return 0; \
    } \
}

DEFINE_RUNTIME(d, double, double_value)
DEFINE_RUNTIME(f, float, float_value)

static int expected_comparison(int op, int i, int j)
{
    if (i >= 6 || j >= 6) return op == NE;
    switch (op) {
    case LT: return rank[i] < rank[j];
    case LE: return rank[i] <= rank[j];
    case GT: return rank[i] > rank[j];
    case GE: return rank[i] >= rank[j];
    case EQ: return rank[i] == rank[j];
    default: return rank[i] != rank[j];
    }
}

static void check_evaluation(const char *operation, int width, int context,
                             int i, int j, int expected, int actual, int right_expected)
{
    checked++;
    if (actual != expected || left_reads != 1 || right_reads != right_expected) {
        failures++;
        printf("FAIL binary%d %s context=%d operands=%d,%d: expected %d, got %d; reads=%d,%d expected=1,%d\n",
               width, operation, context, i, j, expected, actual,
               left_reads, right_reads, right_expected);
    }
}

static void check_runtime_comparisons(void)
{
    int width, i, j, op, context, expected, actual, right_expected;
    for (width = 32; width <= 64; width += 32) {
        for (i = 0; i < 8; i++) {
            for (context = 0; context < 4; context++) {
                left_reads = right_reads = 0;
                actual = width == 32 ? truth_f(context, i) : truth_d(context, i);
                expected = context < 2 ? truth[i] : !truth[i];
                check_evaluation("truth", width, context, i, -1, expected, actual, 0);
            }
            for (j = 0; j < 8; j++) {
                for (op = 0; op < PREDICATES; op++) {
                    expected = expected_comparison(op, i, j);
                    for (context = 0; context < 2; context++) {
                        left_reads = right_reads = 0;
                        if (width == 32)
                            actual = context ? branch_f(op, i, j) : value_f(op, i, j);
                        else
                            actual = context ? branch_d(op, i, j) : value_d(op, i, j);
                        check_evaluation(predicate_name[op], width, context, i, j, expected, actual, 1);
                    }
                }
                for (context = 0; context < 4; context++) {
                    left_reads = right_reads = 0;
                    actual = width == 32 ? logical_f(context, i, j) : logical_d(context, i, j);
                    expected = context < 2 ? truth[i] && truth[j] : truth[i] || truth[j];
                    right_expected = context < 2 ? truth[i] : !truth[i];
                    check_evaluation(context < 2 ? "&&" : "||", width, context,
                                     i, j, expected, actual, right_expected);
                }
            }
        }
    }
}

static void check_runtime_arithmetic(void)
{
    volatile double dz = -0.0, dp = 0.0, done = 1.0, dtwo = 2.0;
    volatile double dtiny = -4.9406564584124654e-324;
    volatile double dlarge = 1.0e300, dmax = 1.7976931348623157e308;
    volatile double dr;
    volatile float fz = -0.0f, fp = 0.0f, fone = 1.0f, ftwo = 2.0f;
    volatile float ftiny = -1.4012984643248171e-45f;
    volatile float fmax = 3.4028234663852886e38f;
    volatile float fr;
    union double_bits d;
    union float_bits f;

    dr = dz + dp; check_double("runtime mixed zero sum", dr, 0, 0);
    dr = dz + dz; check_double("runtime negative zero sum", dr, 0x8000000000000000ULL, 0);
    dr = dz - dp; check_double("runtime negative zero difference", dr, 0x8000000000000000ULL, 0);
    dr = dz - dz; check_double("runtime zero cancellation", dr, 0, 0);
    dr = -dp; check_double("runtime unary zero minus", dr, 0x8000000000000000ULL, 0);
    dr = dz * done; check_double("runtime zero product", dr, 0x8000000000000000ULL, 0);
    dr = dz / done; check_double("runtime zero quotient", dr, 0x8000000000000000ULL, 0);
    dr = done / dz; check_double("runtime division by negative zero", dr, 0xfff0000000000000ULL, 0);
    dr = dtiny / dtwo; check_double("runtime negative underflow store", dr, 0x8000000000000000ULL, 0);
    fr = fz + fp; check_float("runtime mixed zero sum", fr, 0, 0);
    fr = fz + fz; check_float("runtime negative zero sum", fr, 0x80000000U, 0);
    fr = fz - fp; check_float("runtime negative zero difference", fr, 0x80000000U, 0);
    fr = fz - fz; check_float("runtime zero cancellation", fr, 0, 0);
    fr = -fp; check_float("runtime unary zero minus", fr, 0x80000000U, 0);
    fr = fz * fone; check_float("runtime zero product", fr, 0x80000000U, 0);
    fr = fz / fone; check_float("runtime zero quotient", fr, 0x80000000U, 0);
    fr = fone / fz; check_float("runtime division by negative zero", fr, 0xff800000U, 0);
    fr = ftiny / ftwo; check_float("runtime negative underflow store", fr, 0x80000000U, 0);
    dr = (double)fz; check_double("runtime negative zero widening", dr, 0x8000000000000000ULL, 0);
    fr = (float)dz; check_float("runtime negative zero narrowing", fr, 0x80000000U, 0);
    fr = (float)dtiny; check_float("runtime signed narrowing underflow", fr, 0x80000000U, 0);
    fr = (float)dlarge; check_float("runtime narrowing overflow", fr, 0x7f800000U, 0);
    dr = (double)fr; check_double("runtime widening narrowed infinity", dr, 0x7ff0000000000000ULL, 0);
    fr = fmax * ftwo; check_float("runtime float overflow store", fr, 0x7f800000U, 0);
    dr = (double)fr; check_double("runtime widening stored overflow", dr, 0x7ff0000000000000ULL, 0);
    dr = dmax * dtwo; check_double("runtime double overflow store", dr, 0x7ff0000000000000ULL, 0);
    dr = dr * dp; d.value = dr;
    checked++;
    if (!quiet_double(d.bits)) {
        failures++;
        printf("FAIL binary64 runtime infinity times zero: expected quiet NaN, got %016llx\n", d.bits);
    }
    fr = fr * fp; f.value = fr;
    checked++;
    if (!quiet_float(f.bits)) {
        failures++;
        printf("FAIL binary32 runtime infinity times zero: expected quiet NaN, got %08lx\n", (unsigned long)f.bits);
    }
}

int main(void)
{
    unsigned int i;
    if (sizeof(float) != 4 || sizeof(double) != 8 || sizeof(unsigned int) != 4
        || sizeof(unsigned long long) != 8) {
        printf("FAIL IEEE fixture requires binary32/binary64 and 32/64-bit integer storage\n");
        return 1;
    }
    for (i = 0; i < sizeof(static_double) / sizeof(static_double[0]); i++)
        check_double(static_double[i].name, static_double[i].value,
                     static_double[i].bits, static_double[i].nan_arithmetic);
    for (i = 0; i < sizeof(static_float) / sizeof(static_float[0]); i++)
        check_float(static_float[i].name, static_float[i].value,
                    static_float[i].bits, static_float[i].nan_arithmetic);
    for (i = 0; i < sizeof(static_predicate) / sizeof(static_predicate[0]); i++) {
        checked++;
        if (static_predicate[i].value != static_predicate[i].expected) {
            failures++;
            printf("FAIL static predicate %s: expected %d, got %d\n", static_predicate[i].name,
                   static_predicate[i].expected, static_predicate[i].value);
        }
    }
    check_runtime_comparisons();
    check_runtime_arithmetic();
    if (failures) {
        printf("IEEE specials: %u of %lu checks failed\n", failures, checked);
        return 1;
    }
    printf("IEEE specials: %lu checks passed\n", checked);
    return 0;
}
