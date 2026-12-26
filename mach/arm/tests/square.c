/* An operation on a value and itself: a routine wants its operands in two
 * places, and both are the same value. */
extern int printf(const char *, ...);

typedef long long ll;
typedef unsigned long long ull;

#define TEST(name, type, value) \
int name##0(type x) { return (int)(value); } \
int name##1(int p, type x, int q) { type v = p | q; return (int)(value) + (int)v; } \
int name##2(type a, type b, type x) { type r = value; return (int)(r + a * b); }

TEST(mul, ll, x * x)
TEST(div, ll, x / x)
TEST(rem, ll, x % x)
TEST(udiv, ull, x / x)
TEST(urem, ull, x % x)
TEST(dmul, double, x * x)
TEST(ddiv, double, x / x)
TEST(imul, int, x * x)
TEST(idiv, int, x / x)

#define SHOW(name) printf("%d %d %d\n", name##0(5), name##1(0, 5, 0), name##2(2, 3, 5));

int main(void)
{
	SHOW(mul)
	SHOW(div)
	SHOW(rem)
	SHOW(udiv)
	SHOW(urem)
	SHOW(dmul)
	SHOW(ddiv)
	SHOW(imul)
	SHOW(idiv)
	return 0;
}
