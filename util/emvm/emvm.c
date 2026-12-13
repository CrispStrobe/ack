/* emvm: interpreter for em22 images. See emvm.h.
 *
 * Semantics follow util/int, restricted to 2-byte words and pointers and
 * to integer arithmetic. Floating-point instructions trap with EILLINS,
 * as on platforms without floating point.
 *
 * Memory: one byte array, mem[]. EM data starts at address 0 (the line
 * and file slots of hol0 are at 0 and 4), the heap follows the data, and
 * the stack grows down from EM_MEMSIZE.
 *
 * Frames: CAL pushes a 4-byte return status block -- return PC, then the
 * caller's LB -- and sets LB to its address. Locals are at LB-n,
 * arguments at LB+RSB+n, as in util/int (LB, and AB = LB + rsbsize). */

#include "emvm.h"
#include "optab.h"
#ifdef EMVM_HOST_IO
#include "emvm_hostio.h"
#endif

#define RSB 4

/* EM trap numbers used here. */
#define EARRAY 0
#define ERANGE 1
#define ESET 2
#define EIDIVZ 6
#define EHEAP 17
#define EILLINS 18
#define ECASE 20
#define EMEMFLT 21
#define EBADPC 23
#define EBADMON 25

/* e.out header offsets (em_ass, psize 2). */
#define H_MAGIC 0
#define H_WSIZE 8
#define H_PSIZE 10
#define H_NTEXT 16
#define H_NDATA 18
#define H_NPROC 20
#define H_ENTRY 22
#define H_SZDATA 26
#define H_SIZE 32
#define AS_MAGIC 0x0ead /* as_magic in util/ass */

#define STACK_MARGIN 32
#define EXIT_PC 0xffffu

static EMXDATA uint8_t mem[EM_MEMSIZE];

static uint16_t pc, lb, sp, hp, hp_min;
static uint16_t ntext, nproc, proctab;
static uint16_t handler;  /* trap handler proc, or 0 for none */
static uint16_t ignmask;
static uint8_t fra[8];
static int8_t status;     /* 0 running, 1 exited, -1 failed */
static int result;

uint16_t emvm_fault_pc;
uint16_t emvm_bad_mon;
uint8_t emvm_fault_op;
static uint8_t cur_op;

/* ---- memory ---------------------------------------------------------- */

static void fail(int code)
{
	if (status == 0)
	{
		status = -1;
		result = code;
		emvm_fault_pc = pc;
		emvm_fault_op = cur_op;
	}
}

static void trap(uint16_t n);

static uint8_t rd8(uint16_t a)
{
	if (a >= EM_MEMSIZE)
	{
		trap(EMEMFLT);
		return 0;
	}
	return mem[a];
}

static void wr8(uint16_t a, uint8_t v)
{
	if (a >= EM_MEMSIZE)
	{
		trap(EMEMFLT);
		return;
	}
	mem[a] = v;
}

static uint16_t rd16(uint16_t a)
{
	return rd8(a) | ((uint16_t)rd8(a + 1) << 8);
}

static void wr16(uint16_t a, uint16_t v)
{
	wr8(a, (uint8_t)v);
	wr8(a + 1, (uint8_t)(v >> 8));
}

static uint32_t rd32(uint16_t a)
{
	return rd16(a) | ((uint32_t)rd16(a + 2) << 16);
}

static void wr32(uint16_t a, uint32_t v)
{
	wr16(a, (uint16_t)v);
	wr16(a + 2, (uint16_t)(v >> 16));
}

/* Copy n bytes from src to dst; the areas may overlap. */
static void move(uint16_t dst, uint16_t src, uint16_t n)
{
	uint16_t i;
	if (dst < src)
		for (i = 0; i < n; i++)
			wr8(dst + i, rd8(src + i));
	else
		for (i = n; i > 0; i--)
			wr8(dst + i - 1, rd8(src + i - 1));
}

/* ---- stack ----------------------------------------------------------- */

static void push16(uint16_t v)
{
	sp -= 2;
	wr16(sp, v);
}

static uint16_t pop16(void)
{
	uint16_t v = rd16(sp);
	sp += 2;
	return v;
}

static void push32(uint32_t v)
{
	sp -= 4;
	wr32(sp, v);
}

static uint32_t pop32(void)
{
	uint32_t v = rd32(sp);
	sp += 4;
	return v;
}

/* Integers of size s (1, 2 or 4) on the stack; 1 occupies a word. */
static int32_t pops(uint16_t s)
{
	if (s == 4)
		return (int32_t)pop32();
	if (s == 1)
		return (int8_t)pop16();
	if (s != 2)
		trap(EILLINS);
	return (int16_t)pop16();
}

static uint32_t popu(uint16_t s)
{
	if (s == 4)
		return pop32();
	if (s == 1)
		return (uint8_t)pop16();
	if (s != 2)
		trap(EILLINS);
	return pop16();
}

static void pushs(uint16_t s, uint32_t v)
{
	if (s == 4)
		push32(v);
	else
		push16((uint16_t)v);
}

static void zeros(uint16_t n)
{
	while (n--)
		wr8(--sp, 0);
}

/* ---- image ----------------------------------------------------------- */

static uint16_t img16(uint16_t i)
{
	return em_image(i) | ((uint16_t)em_image(i + 1) << 8);
}

static uint8_t fetch(void)
{
	if (pc >= ntext)
	{
		trap(EBADPC);
		return 0;
	}
	return em_image(H_SIZE + pc++);
}

/* Fill EM data from the image's initialisation descriptors. Returns the
 * image offset just past them (the procedure table). */
static uint16_t load_data(uint16_t at, uint16_t ndata)
{
	uint16_t pos = 0, prev = 0;
	uint16_t i, j, count;
	uint8_t type;

	for (i = 0; i < ndata; i++)
	{
		type = em_image(at++);
		if (type == 0)
		{
			uint16_t diff = pos - prev;
			count = img16(at);
			at += 2;
			while (count--)
			{
				move(pos, pos - diff, diff);
				pos += diff;
			}
			continue;
		}
		count = em_image(at++);
		prev = pos;
		switch (type)
		{
			case 1: /* uninitialised words */
				for (j = 0; j < count; j++, pos += 2)
					wr16(pos, 0);
				break;
			case 2: /* bytes */
				for (j = 0; j < count; j++)
					wr8(pos++, em_image(at++));
				break;
			case 3: /* words */
			case 4: /* data pointers */
			case 5: /* instruction pointers */
				for (j = 0; j < count; j++, pos += 2, at += 2)
					wr16(pos, img16(at));
				break;
			case 6: /* integer of size count */
			case 7: /* unsigned of size count */
				for (j = 0; j < count; j++)
					wr8(pos++, em_image(at++));
				break;
			case 8: /* float of size count: no floating point; zero */
				for (j = 0; j < count; j++)
					wr8(pos++, 0);
				while (em_image(at++))
					;
				break;
			default:
				fail(EMVM_EBADIMAGE);
				return at;
		}
	}
	return at;
}

/* ---- calls and traps ------------------------------------------------- */

static void call(uint16_t p)
{
	uint16_t nloc, ep;

	if (p >= nproc)
	{
		trap(EBADPC);
		return;
	}
	nloc = img16(proctab + 4 * p);
	ep = img16(proctab + 4 * p + 2);
	if ((uint16_t)(sp - hp) < (uint16_t)(nloc + RSB + STACK_MARGIN))
	{
		fail(EMVM_ESTACK);
		return;
	}
	sp -= RSB;
	wr16(sp, pc);
	wr16(sp + 2, lb);
	lb = sp;
	zeros(nloc);
	pc = ep;
}

static void ret(uint16_t s)
{
	uint16_t i;
	for (i = 0; i < s && i < sizeof(fra); i++)
		fra[i] = rd8(sp + i);
	sp = lb;
	pc = rd16(sp);
	lb = rd16(sp + 2);
	sp += RSB;
}

static void trap(uint16_t n)
{
	if (status != 0)
		return;
	if (n < 16 && (ignmask & (1u << n)))
		return;
	if (handler != 0)
	{
		/* The handler is disarmed while it runs, as on the native
		 * runtimes; it may re-arm itself with sig. */
		uint16_t h = handler;
		handler = 0;
		push16(n);
		call(h);
		return;
	}
	fail(256 + n);
}

/* ---- monitor calls --------------------------------------------------- */

static void push_err(uint16_t e)
{
	push16(e);
	push16(e);
}

static void monitor(void)
{
	uint16_t call_nr = pop16();
	uint16_t fd, buf, n, i;
	int c;

#ifdef EMVM_HOST_IO
	c = emvm_host_monitor(call_nr, mem, EM_MEMSIZE, &sp);
	if (c) {
		if (c < 0) trap(EMEMFLT);
		return;
	}
#endif

	switch (call_nr)
	{
		case 1: /* exit */
			n = pop16();
			if (status == 0)
			{
				/* Keep normal exits out of the trap and failure codes. */
				result = (uint8_t)n;
				status = 1;
			}
			return;

		case 3: /* read */
			fd = pop16();
			buf = pop16();
			n = pop16();
			if (fd != 0)
			{
				push_err(9); /* EBADF */
				return;
			}
			for (i = 0; i < n; i++)
			{
				if ((c = em_getc()) < 0)
					break;
				wr8(buf + i, (uint8_t)c);
				if (c == '\n')
				{
					i++;
					break;
				}
			}
			push16(i);
			push16(0);
			return;

		case 4: /* write */
			fd = pop16();
			buf = pop16();
			n = pop16();
			if (fd != 1 && fd != 2)
			{
				push_err(9); /* EBADF */
				return;
			}
			for (i = 0; i < n; i++)
				em_putc(rd8(buf + i));
			push16(n);
			push16(0);
			return;

		case 6: /* close */
			pop16();
			push16(0);
			return;

		case 19: /* lseek: the only descriptors are nonseekable console streams */
			fd = pop16();
			pop32(); /* signed 32-bit file offset */
			pop16(); /* whence */
			push_err(fd <= 2 ? 29 : 9); /* ESPIPE or EBADF */
			return;

		case 20: /* getpid */
			push16(1);
			push16(0);
			return;

		case 35: /* ftime(struct timeb*): there is no clock; time 0 */
			buf = pop16();
			for (i = 0; i < 10; i++) /* time 4, millitm 2, timezone 2, dstflag 2 */
				wr8(buf + i, 0);
			push16(0);
			return;

		case 48: /* sigtrp(trap, signal): there are no signals; accept */
			pop16();
			pop16();
			push16((uint16_t)-2); /* no previous mapping */
			push16(0);
			return;

		case 54: /* ioctl: no terminal control */
			pop16();
			pop16();
			pop16();
			push_err(25); /* ENOTTY */
			return;

		default:
			emvm_bad_mon = call_nr;
			trap(EBADMON);
			return;
	}
}

/* ---- the interpreter ------------------------------------------------- */

static uint16_t local(int16_t n)
{
	return (n < 0) ? lb + n : lb + RSB + n;
}

static int16_t cmp32(int32_t a, int32_t b)
{
	return (a < b) ? -1 : (a > b) ? 1 : 0;
}

static int16_t cmpu32(uint32_t a, uint32_t b)
{
	return (a < b) ? -1 : (a > b) ? 1 : 0;
}

static void step(void)
{
	EMCODE const int8_t* tab = optab_prim;
	uint8_t b = fetch();
	uint8_t kind;
	int32_t n = 0;
	uint16_t a, t, s;
	int32_t x, y;
	uint32_t u, v;
	uint8_t mn;

	if (b == 254)
	{
		tab = optab_sec;
		b = fetch();
	}
	else if (b == 255)
	{
		tab = optab_tert;
		b = fetch();
	}
	mn = (uint8_t)tab[3 * b];
	kind = (uint8_t)tab[3 * b + 1];
	cur_op = mn;

	switch (kind & 0x0f)
	{
		case K_NONE:
			break;
		case K_IMPL:
			n = (int16_t)pop16();
			break;
		case K_MINI:
			n = tab[3 * b + 2];
			break;
		case K_SHORT:
			/* A negative high byte is valid for backward branches. */
			n = (int32_t)tab[3 * b + 2] * 256 + fetch();
			if (kind & KF_W)
				n *= 2;
			break;
		case K_S2:
			n = (int16_t)((uint16_t)fetch() << 8);
			n |= fetch();
			if (kind & KF_W)
				n *= 2;
			break;
		case K_U2:
			n = (uint16_t)fetch() << 8;
			n |= fetch();
			if (kind & KF_W)
				n *= 2;
			break;
		case K_S4:
			n = (uint32_t)fetch() << 24;
			n |= (uint32_t)fetch() << 16;
			n |= (uint16_t)fetch() << 8;
			n |= fetch();
			if (kind & KF_W)
				n *= 2;
			break;
	}
	s = (uint16_t)n;

	switch (mn)
	{
		/* -- loads ------------------------------------------------------ */
		case OP_LOC: push16((uint16_t)n); break;
		case OP_LDC: push32((uint32_t)n); break;
		case OP_LOL: push16(rd16(local((int16_t)n))); break;
		case OP_LDL: push32(rd32(local((int16_t)n))); break;
		case OP_LOE: push16(rd16(s)); break;
		case OP_LDE: push32(rd32(s)); break;
		case OP_LIL: push16(rd16(rd16(local((int16_t)n)))); break;
		case OP_LOF: a = pop16(); push16(rd16(a + s)); break;
		case OP_LDF: a = pop16(); push32(rd32(a + s)); break;
		case OP_LAL: push16(local((int16_t)n)); break;
		case OP_LAE: push16(s); break;
		case OP_LXL:
		case OP_LXA:
			a = lb;
			for (t = 0; t < s; t++)
				a = rd16(a + RSB);
			push16(mn == OP_LXA ? a + RSB : a);
			break;
		case OP_LPB: push16(pop16() + RSB); break;
		case OP_DCH: push16(rd16(pop16() + 2)); break;
		case OP_LPI: push16(s); break;
		case OP_LOS:
			s = pop16();
			/* fall through */
		case OP_LOI:
			a = pop16();
			if (s == 1)
				push16(rd8(a));
			else
			{
				sp -= s;
				move(sp, a, s);
			}
			break;
		case OP_LOR:
			if (s == 0)
				push16(lb);
			else if (s == 1)
			{
				a = sp;
				push16(a);
			}
			else
				push16(hp);
			break;

		/* -- stores ----------------------------------------------------- */
		case OP_STL: a = local((int16_t)n); wr16(a, pop16()); break;
		case OP_SDL: a = local((int16_t)n); wr32(a, pop32()); break;
		case OP_STE: wr16(s, pop16()); break;
		case OP_SDE: wr32(s, pop32()); break;
		case OP_SIL: a = rd16(local((int16_t)n)); wr16(a, pop16()); break;
		case OP_STF: a = pop16(); wr16(a + s, pop16()); break;
		case OP_SDF: a = pop16(); wr32(a + s, pop32()); break;
		case OP_STS:
			s = pop16();
			/* fall through */
		case OP_STI:
			a = pop16();
			if (s == 1)
				wr8(a, (uint8_t)pop16());
			else
			{
				move(a, sp, s);
				sp += s;
			}
			break;
		case OP_STR:
			a = pop16();
			if (s == 0)
				lb = a;
			else if (s == 1)
				sp = a;
			else if (a < (uint16_t)(sp - STACK_MARGIN) && a >= hp_min)
				hp = a;
			else
				trap(EHEAP);
			break;

		/* -- integer arithmetic ----------------------------------------- */
		/* Sign-extend on load, then wrap even when s is four bytes and
		 * the result would overflow a signed host int32_t. */
		case OP_ADI: v = pops(s); u = pops(s); pushs(s, u + v); break;
		case OP_SBI: v = pops(s); u = pops(s); pushs(s, u - v); break;
		case OP_MLI: v = pops(s); u = pops(s); pushs(s, u * v); break;
		case OP_DVI:
		case OP_RMI:
			y = pops(s);
			x = pops(s);
			if (y == 0)
			{
				trap(EIDIVZ);
				pushs(s, 0);
				break;
			}
			/* INT32_MIN / -1 and the corresponding remainder are
			 * undefined in C. Negate in the unsigned domain instead. */
			if (y == -1)
				pushs(s, mn == OP_DVI ? -(uint32_t)x : 0);
			else
				pushs(s, mn == OP_DVI ? x / y : x % y);
			break;
		case OP_NGI: u = pops(s); pushs(s, -u); break;
		case OP_ADU: v = popu(s); u = popu(s); pushs(s, u + v); break;
		case OP_SBU: v = popu(s); u = popu(s); pushs(s, u - v); break;
		case OP_MLU: v = popu(s); u = popu(s); pushs(s, u * v); break;
		case OP_DVU:
		case OP_RMU:
			v = popu(s);
			u = popu(s);
			if (v == 0)
			{
				trap(EIDIVZ);
				pushs(s, 0);
				break;
			}
			pushs(s, mn == OP_DVU ? u / v : u % v);
			break;
		case OP_SLI:
		case OP_SLU:
			t = pop16();
			u = popu(s);
			pushs(s, (t >= 32) ? 0 : u << t);
			break;
		case OP_SRI:
			t = pop16();
			x = pops(s);
			pushs(s, (t >= 32) ? (x < 0 ? -1 : 0) : x >> t);
			break;
		case OP_SRU:
			t = pop16();
			u = popu(s);
			pushs(s, (t >= 32) ? 0 : u >> t);
			break;
		case OP_ROL:
		case OP_ROR:
			t = pop16() % (s * 8);
			u = popu(s);
			if (mn == OP_ROR)
				t = (s * 8 - t) % (s * 8);
			if (t)
			{
				u = (u << t) | (u >> (s * 8 - t));
			}
			pushs(s, u);
			break;
		case OP_INC: push16(pop16() + 1); break;
		case OP_DEC: push16(pop16() - 1); break;
		case OP_INL: a = local((int16_t)n); wr16(a, rd16(a) + 1); break;
		case OP_DEL: a = local((int16_t)n); wr16(a, rd16(a) - 1); break;
		case OP_INE: wr16(s, rd16(s) + 1); break;
		case OP_DEE: wr16(s, rd16(s) - 1); break;
		case OP_ZRL: wr16(local((int16_t)n), 0); break;
		case OP_ZRE: wr16(s, 0); break;
		case OP_ZER: zeros(s); break;

		/* -- pointers --------------------------------------------------- */
		case OP_ADP: push16(pop16() + s); break;
		case OP_ADS: x = pops(s); push16(pop16() + (uint16_t)x); break;
		case OP_SBS:
			t = pop16();
			a = pop16();
			/* Two 16-bit addresses can differ by more than INT16_MAX.
			 * Subtract at full width and let pushs narrow only SBS 2. */
			pushs(s, (uint32_t)a - t);
			break;

		/* -- logic and sets --------------------------------------------- */
		case OP_AND:
		case OP_IOR:
		case OP_XOR:
			for (t = 0; t < s; t++)
			{
				uint8_t p = rd8(sp + t), q = rd8(sp + s + t);
				wr8(sp + s + t, mn == OP_AND ? p & q : mn == OP_IOR ? p | q : p ^ q);
			}
			sp += s;
			break;
		case OP_COM:
			for (t = 0; t < s; t++)
				wr8(sp + t, ~rd8(sp + t));
			break;
		case OP_INN:
			t = pop16();
			a = (t < s * 8) ? (rd8(sp + (t >> 3)) >> (t & 7)) & 1 : 0;
			sp += s;
			push16(a);
			break;
		case OP_SET:
			t = pop16();
			zeros(s);
			if (t < s * 8)
				wr8(sp + (t >> 3), rd8(sp + (t >> 3)) | (1 << (t & 7)));
			else
				trap(ESET);
			break;

		/* -- conversions ------------------------------------------------ */
		case OP_CII:
		case OP_CIU:
		case OP_CUI:
		case OP_CUU:
			t = pop16(); /* destination size */
			a = pop16(); /* source size */
			if (mn == OP_CII || mn == OP_CIU)
				pushs(t, (uint32_t)pops(a));
			else
				pushs(t, popu(a));
			break;

		/* -- comparisons ------------------------------------------------ */
		case OP_CMI: y = pops(s); x = pops(s); push16(cmp32(x, y)); break;
		case OP_CMU: v = popu(s); u = popu(s); push16(cmpu32(u, v)); break;
		case OP_CMP: t = pop16(); a = pop16(); push16(cmpu32(a, t)); break;
		case OP_CMS:
			a = 0;
			for (t = 0; t < s; t++)
				if (rd8(sp + t) != rd8(sp + s + t))
					a = 1;
			sp += 2 * s;
			push16(a);
			break;
		case OP_TLT: push16((int16_t)pop16() < 0); break;
		case OP_TLE: push16((int16_t)pop16() <= 0); break;
		case OP_TEQ: push16(pop16() == 0); break;
		case OP_TNE: push16(pop16() != 0); break;
		case OP_TGE: push16((int16_t)pop16() >= 0); break;
		case OP_TGT: push16((int16_t)pop16() > 0); break;

		/* -- branches --------------------------------------------------- */
		case OP_BRA: pc += s; break;
		case OP_ZLT: if ((int16_t)pop16() < 0) pc += s; break;
		case OP_ZLE: if ((int16_t)pop16() <= 0) pc += s; break;
		case OP_ZEQ: if (pop16() == 0) pc += s; break;
		case OP_ZNE: if (pop16() != 0) pc += s; break;
		case OP_ZGE: if ((int16_t)pop16() >= 0) pc += s; break;
		case OP_ZGT: if ((int16_t)pop16() > 0) pc += s; break;
		case OP_BLT:
		case OP_BLE:
		case OP_BEQ:
		case OP_BNE:
		case OP_BGE:
		case OP_BGT:
			x = (int16_t)pop16(); /* top */
			y = (int16_t)pop16(); /* second */
			if ((mn == OP_BLT && y < x) || (mn == OP_BLE && y <= x)
			    || (mn == OP_BEQ && y == x) || (mn == OP_BNE && y != x)
			    || (mn == OP_BGE && y >= x) || (mn == OP_BGT && y > x))
				pc += s;
			break;
		case OP_CSA:
			a = pop16(); /* descriptor */
			x = (int16_t)pop16() - (int16_t)rd16(a + 2);
			t = 0;
			if (x >= 0 && x <= (int16_t)rd16(a + 4))
				t = rd16(a + 6 + 2 * (uint16_t)x);
			if (t == 0 && (t = rd16(a)) == 0)
				trap(ECASE);
			else
				pc = t;
			break;
		case OP_CSB:
			a = pop16(); /* descriptor */
			x = (int16_t)pop16();
			t = 0;
			for (u = rd16(a + 2); u > 0; u--)
				if ((int16_t)rd16(a + 4 * (uint16_t)u) == x)
				{
					t = rd16(a + 4 * (uint16_t)u + 2);
					break;
				}
			if (u == 0)
				t = rd16(a);
			if (t == 0)
				trap(ECASE);
			else
				pc = t;
			break;

		/* -- procedures ------------------------------------------------- */
		case OP_CAL: call(s); break;
		case OP_CAI: call(pop16()); break;
		case OP_RET: ret(s); break;
		case OP_LFR:
			sp -= s;
			for (t = 0; t < s && t < sizeof(fra); t++)
				wr8(sp + t, fra[t]);
			break;
		case OP_ASP:
			if (n < 0)
				zeros((uint16_t)-n);
			else
				sp += s;
			break;
		case OP_ASS:
			x = pops(s);
			if (x < 0)
				zeros((uint16_t)-x);
			else
				sp += (uint16_t)x;
			break;
		case OP_DUS:
			s = pop16();
			/* fall through */
		case OP_DUP:
			sp -= s;
			move(sp, sp + s, s);
			break;
		case OP_EXG:
			for (t = 0; t < s; t++)
			{
				uint8_t p = rd8(sp + t);
				wr8(sp + t, rd8(sp + s + t));
				wr8(sp + s + t, p);
			}
			break;
		case OP_BLS:
			s = pop16();
			/* fall through */
		case OP_BLM:
			t = pop16(); /* destination */
			a = pop16(); /* source */
			move(t, a, s);
			break;

		/* -- checks, traps, misc ---------------------------------------- */
		case OP_LAR:
		case OP_SAR:
		case OP_AAR:
			t = pop16(); /* descriptor: lower bound, range, element size */
			x = (int16_t)pop16() - (int16_t)rd16(t);
			a = pop16();
			if (x < 0 || x > (int16_t)rd16(t + 2))
				trap(EARRAY);
			s = rd16(t + 4);
			a += (uint16_t)x * s;
			if (mn == OP_AAR)
				push16(a);
			else if (mn == OP_LAR)
			{
				if (s == 1)
					push16(rd8(a));
				else
				{
					sp -= s;
					move(sp, a, s);
				}
			}
			else if (s == 1)
				wr8(a, (uint8_t)pop16());
			else
			{
				move(a, sp, s);
				sp += s;
			}
			break;
		case OP_RCK:
			a = pop16();
			x = (int16_t)rd16(sp);
			if (x < (int16_t)rd16(a) || x > (int16_t)rd16(a + 2))
				trap(ERANGE);
			break;
		case OP_LIN: wr16(0, s); break;
		case OP_LNI: wr16(0, rd16(0) + 1); break;
		case OP_FIL: wr16(4, s); break;
		case OP_MON: monitor(); break;
		case OP_NOP: break;
		case OP_TRP: trap(pop16()); break;
		case OP_SIG: /* -2 restores the default; none reads back as 0 */
			t = handler;
			handler = pop16();
			if (handler == (uint16_t)-2)
				handler = 0;
			push16(t);
			break;
		case OP_SIM: ignmask = pop16(); break;
		case OP_LIM: push16(ignmask); break;
		case OP_GTO: /* descriptor: PC, SP, LB */
			a = s;
			pc = rd16(a);
			t = rd16(a + 2);
			lb = rd16(a + 4);
			sp = t;
			break;
		case OP_RTT:
			ret(0);
			sp += 2; /* the trap number */
			break;

		default: /* floating point, and anything not listed above */
			trap(EILLINS);
			break;
	}
}

int emvm_run(void)
{
	uint16_t ndata, szdata, entry;

	status = 0;
	result = 0;
	handler = 0;
	ignmask = 0;
	cur_op = 0;
	pc = 0;

	if (img16(H_MAGIC) != AS_MAGIC || img16(H_WSIZE) != 2 || img16(H_PSIZE) != 2)
		return EMVM_EBADIMAGE;
	ntext = img16(H_NTEXT);
	ndata = img16(H_NDATA);
	nproc = img16(H_NPROC);
	entry = img16(H_ENTRY);
	szdata = img16(H_SZDATA);
	if ((uint32_t)szdata + 64 > EM_MEMSIZE)
		return EMVM_ENOMEM;

	proctab = load_data(H_SIZE + ntext, ndata);
	if (status != 0)
		return result;

	/* Heap after the data; then an empty argv/envp: one null pointer. */
	hp = szdata;
	wr16(hp, 0);
	hp += 2;
	hp_min = hp;

	/* _m_a_i_n(argc = 0, argv, envp) returning to EXIT_PC. */
	sp = EM_MEMSIZE;
	lb = sp;
	push16(szdata); /* envp */
	push16(szdata); /* argv */
	push16(0);      /* argc */
	pc = EXIT_PC;
	call(entry);

	while (status == 0)
	{
		if (pc == EXIT_PC)
		{
			result = fra[0]; /* Same exit byte as monitor call 1. */
			status = 1;
			break;
		}
		step();
	}
	return result;
}
