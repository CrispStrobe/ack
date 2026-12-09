/* printf's %e %f %g on the i51 platforms, at their edges (I51-PLAN
 * M3.30): precision 0..9 in each form, rounding ties and carries out
 * (9.9999 -> "10.00"), zeroes and negative zero, the ends of the exponent
 * range (FLT_MAX, FLT_MIN, the smallest subnormal), long precisions,
 * widths and flags. The expected strings are glibc's for the same
 * single-precision values. The table is in code memory (<i51code.h>), so
 * that it fits the parts with little RAM: each item is the format and
 * the expected string, each NUL-terminated; its value is in bits[]. A
 * failing case reports 0x100 + its index. */
#include <stdio.h>
#include <string.h>
#include <i51code.h>
#include "test.h"

static CODE_TABLE(char, text)[] =
	"%.0f\0" "3\0"
	"%.1f\0" "2.7\0"
	"%.2f\0" "2.72\0"
	"%.3f\0" "2.718\0"
	"%.4f\0" "2.7183\0"
	"%.5f\0" "2.71828\0"
	"%.6f\0" "2.718282\0"
	"%.7f\0" "2.7182817\0"
	"%.8f\0" "2.71828175\0"
	"%.9f\0" "2.718281746\0"
	"%.0e\0" "-1e-04\0"
	"%.1e\0" "-1.2e-04\0"
	"%.2e\0" "-1.23e-04\0"
	"%.3e\0" "-1.235e-04\0"
	"%.4e\0" "-1.2346e-04\0"
	"%.5e\0" "-1.23456e-04\0"
	"%.6e\0" "-1.234560e-04\0"
	"%.7e\0" "-1.2345600e-04\0"
	"%.8e\0" "-1.23456004e-04\0"
	"%.9e\0" "-1.234560041e-04\0"
	"%.0g\0" "1e+05\0"
	"%.1g\0" "1e+05\0"
	"%.2g\0" "9.9e+04\0"
	"%.3g\0" "9.88e+04\0"
	"%.4g\0" "9.877e+04\0"
	"%.5g\0" "98765\0"
	"%.6g\0" "98765.4\0"
	"%.7g\0" "98765.43\0"
	"%.8g\0" "98765.43\0"
	"%.9g\0" "98765.4297\0"
	"%#.0g\0" "0.001\0"
	"%#.1g\0" "0.001\0"
	"%#.2g\0" "0.0010\0"
	"%#.3g\0" "0.000999\0"
	"%#.4g\0" "0.0009990\0"
	"%#.5g\0" "0.00099900\0"
	"%#.6g\0" "0.000999000\0"
	"%#.7g\0" "0.0009990000\0"
	"%#.8g\0" "0.00099900004\0"
	"%#.9g\0" "0.000999000040\0"
	"%.2f\0" "10.00\0"
	"%.1f\0" "-0.9\0"
	"%.0f\0" "100\0"
	"%.0f\0" "98\0"
	"%.0f\0" "0\0"
	"%.0f\0" "2\0"
	"%.1f\0" "0.2\0"
	"%.1f\0" "0.3\0"
	"%.3e\0" "1.000e+01\0"
	"%.0e\0" "1e+01\0"
	"%.0e\0" "8e+00\0"
	"%g\0" "1e+06\0"
	"%g\0" "9.9999e-05\0"
	"%.2g\0" "-0.1\0"
	"%.4f\0" "-0.0000\0"
	"%e\0" "-0.000000e+00\0"
	"%g\0" "0\0"
	"%.3f\0" "0.000\0"
	"%#.0e\0" "0.e+00\0"
	"%+g\0" "+0\0"
	"% f\0" "-0.000000\0"
	"%e\0" "3.400000e+38\0"
	"%f\0" "340282346638528859811704183484516925440.000000\0"
	"%E\0" "9.999999E-39\0"
	"%g\0" "1.4013e-45\0"
	"%.9e\0" "1.175494211e-38\0"
	"%.3e\0" "1.175e-38\0"
	"%G\0" "1E+10\0"
	"%.1e\0" "-1.2e+02\0"
	"%.15g\0" "0.100000001490116\0"
	"%+.0e\0" "+5e-05\0"
	"%.30f\0" "0.000000000000000000009999999683\0"
	"%.40e\0" "3.3333334326744079589843750000000000000000e-01\0"
	"%12.3e|\0" "  -1.000e-05|\0"
	"%-12.3g|\0" "31.4        |\0"
	"%012.4f\0" "-000003.1416\0"
	"%+12f\0" "+1000000.000000\0"
	"";

/* the values, low word first */
static CODE_TABLE(unsigned int, bits)[] = {
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0xf854, 0x402d,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0x73f8, 0xb901,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xe6b7, 0x47c0,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xf0e1, 0x3a82,
	0xff97, 0x411f,
	0x3333, 0xbf73,
	0x0000, 0x42c7,
	0x0000, 0x42c5,
	0x0000, 0x3f00,
	0x0000, 0x3fc0,
	0x0000, 0x3e80,
	0x3333, 0x3eb3,
	0xfe5d, 0x411f,
	0x0000, 0x4118,
	0x0000, 0x4108,
	0x23f8, 0x4974,
	0xb68e, 0x38d1,
	0xfb16, 0xbdcb,
	0xc5ac, 0xb827,
	0x0000, 0x8000,
	0x0000, 0x0000,
	0x0000, 0x0000,
	0x0000, 0x0000,
	0x0000, 0x0000,
	0x0000, 0x8000,
	0xc99e, 0x7f7f,
	0xffff, 0x7f7f,
	0xe3ee, 0x006c,
	0x0001, 0x0000,
	0xffff, 0x007f,
	0x0000, 0x0080,
	0x02f9, 0x5015,
	0xe979, 0xc2f6,
	0xcccd, 0x3dcc,
	0xb717, 0x3851,
	0xe508, 0x1e3c,
	0xaaab, 0x3eaa,
	0xc5ac, 0xb727,
	0x53c3, 0x41fb,
	0x0fd0, 0xc049,
	0x2400, 0x4974,
};

static char f[10], buf[48];
static union {
	unsigned long l;
	float f;
} u;

int main(void)
{
	unsigned int pos = 0, i = 0;
	unsigned char j, c;
	int n;

	while (CODE_READ8(text, pos))
	{
		j = 0;
		while ((f[j++] = CODE_READ8(text, pos++)) != 0)
			;
		u.l = CODE_READ16(bits, 2 * i)
		    | (unsigned long)CODE_READ16(bits, 2 * i + 1) << 16;
		n = sprintf(buf, f, u.f);
		for (j = 0; (c = CODE_READ8(text, pos + j)) == buf[j] && c; j++)
			;
		if (c || buf[j] || j != n)
			fail(0x100 + i);
		while (CODE_READ8(text, pos++))
			;
		i++;
	}
	ASSERT(i == 77);
	finished();
	return 0;
}
