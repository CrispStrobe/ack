/*
 * AVR (ATmega328P, avr5) assembler: keywords.
 *
 * Two-register instructions share one token (RRR) whose value is the opcode
 * base: 0000 11rd dddd rrrr and its relatives.  The one-register group (ONEOP)
 * and the immediate group (IMM8) work the same way.
 *
 * `lo8', `hi8', `pm_lo8', `pm_hi8' and `pm' are operators of the instruction
 * grammar, not of the expression grammar (which has no call syntax), so they
 * take their argument in parentheses and are recognised per operand.
 */
#define RCSID3 "$Id$"

/* registers */
{0,	REG,	0,	"r0"},
{0,	REG,	1,	"r1"},
{0,	REG,	2,	"r2"},
{0,	REG,	3,	"r3"},
{0,	REG,	4,	"r4"},
{0,	REG,	5,	"r5"},
{0,	REG,	6,	"r6"},
{0,	REG,	7,	"r7"},
{0,	REG,	8,	"r8"},
{0,	REG,	9,	"r9"},
{0,	REG,	10,	"r10"},
{0,	REG,	11,	"r11"},
{0,	REG,	12,	"r12"},
{0,	REG,	13,	"r13"},
{0,	REG,	14,	"r14"},
{0,	REG,	15,	"r15"},
{0,	REG,	16,	"r16"},
{0,	REG,	17,	"r17"},
{0,	REG,	18,	"r18"},
{0,	REG,	19,	"r19"},
{0,	REG,	20,	"r20"},
{0,	REG,	21,	"r21"},
{0,	REG,	22,	"r22"},
{0,	REG,	23,	"r23"},
{0,	REG,	24,	"r24"},
{0,	REG,	25,	"r25"},
{0,	REG,	26,	"r26"},
{0,	REG,	27,	"r27"},
{0,	REG,	28,	"r28"},
{0,	REG,	29,	"r29"},
{0,	REG,	30,	"r30"},
{0,	REG,	31,	"r31"},

/* the pointer registers of the memory operands */
{0,	PTR,	0,	"X"},
{0,	PTR,	1,	"Y"},
{0,	PTR,	2,	"Z"},

/* two-register forms: OP rd,rr */
{0,	RRR,	0x0c00,	"add"},
{0,	RRR,	0x1c00,	"adc"},
{0,	RRR,	0x1800,	"sub"},
{0,	RRR,	0x0800,	"sbc"},
{0,	RRR,	0x2000,	"and"},
{0,	RRR,	0x2800,	"or"},
{0,	RRR,	0x2400,	"eor"},
{0,	RRR,	0x2c00,	"mov"},
{0,	RRR,	0x1400,	"cp"},
{0,	RRR,	0x0400,	"cpc"},
{0,	RRR,	0x9c00,	"mul"},
{0,	RRR,	0x1000,	"cpse"},

/* one-register pseudos of the two-register group */
{0,	PSEUDO,	0x0c00,	"lsl"},		/* add rd,rd */
{0,	PSEUDO,	0x1c00,	"rol"},		/* adc rd,rd */
{0,	PSEUDO,	0x2000,	"tst"},		/* and rd,rd */
{0,	PSEUDO,	0x2400,	"clr"},		/* eor rd,rd */

/* one-register instructions: OP rd */
{0,	ONEOP,	0x9400,	"com"},
{0,	ONEOP,	0x9401,	"neg"},
{0,	ONEOP,	0x9402,	"swap"},
{0,	ONEOP,	0x9403,	"inc"},
{0,	ONEOP,	0x9405,	"asr"},
{0,	ONEOP,	0x9406,	"lsr"},
{0,	ONEOP,	0x9407,	"ror"},
{0,	ONEOP,	0x940a,	"dec"},
{0,	ONEOP,	0x920f,	"push"},
{0,	ONEOP,	0x900f,	"pop"},

/* immediate forms: OP rd,K (K in both nibbles) */
{0,	IMM8,	0xe000,	"ldi"},
{0,	IMM8,	0x7000,	"andi"},
{0,	IMM8,	0x6000,	"ori"},
{0,	IMM8,	0x5000,	"subi"},
{0,	IMM8,	0x4000,	"sbci"},
{0,	IMM8,	0x3000,	"cpi"},

/* immediate pseudos */
{0,	PSEUD8,	0x6000,	"sbr"},		/* ori rd,K */
{0,	CBR,	0x7000,	"cbr"},		/* andi rd,~K */

{0,	SER,	0x0000,	"ser"},		/* ldi rd,0xff */

/* adiw/sbiw: OP r24|r26|r28|r30, 0..63 */
{0,	ADDIW,	0x9600,	"adiw"},
{0,	ADDIW,	0x9700,	"sbiw"},

{0,	MOVW,	0,	"movw"},

/* i/o and bit operands */
{0,	INOP,	0,	"in"},
{0,	OUTOP,	0,	"out"},
{0,	IOBIT,	0x9a00,	"sbi"},
{0,	IOBIT,	0x9800,	"cbi"},
{0,	IOBIT,	0x9900,	"sbic"},
{0,	IOBIT,	0x9b00,	"sbis"},
{0,	BITREG,	0xfc00,	"sbrc"},
{0,	BITREG,	0xfe00,	"sbrs"},
{0,	BITREG,	0xfa00,	"bst"},
{0,	BITREG,	0xf800,	"bld"},
{0,	BSET,	0x9408,	"bset"},
{0,	BSET,	0x9488,	"bclr"},

/* the status-register aliases: single instructions, no operand */
{0,	SREGN,	0x9408,	"sec"},
{0,	SREGN,	0x9418,	"sez"},
{0,	SREGN,	0x9428,	"sen"},
{0,	SREGN,	0x9438,	"sev"},
{0,	SREGN,	0x9448,	"ses"},
{0,	SREGN,	0x9458,	"seh"},
{0,	SREGN,	0x9468,	"set"},
{0,	SREGN,	0x9478,	"sei"},
{0,	SREGN,	0x9488,	"clc"},
{0,	SREGN,	0x9498,	"clz"},
{0,	SREGN,	0x94a8,	"cln"},
{0,	SREGN,	0x94b8,	"clv"},
{0,	SREGN,	0x94c8,	"cls"},
{0,	SREGN,	0x94d8,	"clh"},
{0,	SREGN,	0x94e8,	"clt"},
{0,	SREGN,	0x94f8,	"cli"},

/* conditional branches: the opcode carries the status-bit field */
{0,	BRANCH,	0xf000,	"brcs"},
{0,	BRANCH,	0xf000,	"brlo"},
{0,	BRANCH,	0xf400,	"brcc"},
{0,	BRANCH,	0xf400,	"brsh"},
{0,	BRANCH,	0xf001,	"breq"},
{0,	BRANCH,	0xf401,	"brne"},
{0,	BRANCH,	0xf002,	"brmi"},
{0,	BRANCH,	0xf402,	"brpl"},
{0,	BRANCH,	0xf004,	"brlt"},
{0,	BRANCH,	0xf404,	"brge"},
{0,	BRANCH,	0xf005,	"brhs"},
{0,	BRANCH,	0xf405,	"brhc"},
{0,	BRANCH,	0xf006,	"brts"},
{0,	BRANCH,	0xf406,	"brtc"},
{0,	BRANCH,	0xf003,	"brvs"},
{0,	BRANCH,	0xf403,	"brvc"},
{0,	BRANCH,	0xf007,	"brie"},
{0,	BRANCH,	0xf407,	"brid"},

/* the general forms */
{0,	BRANCH,	0xf000,	"brbs"},
{0,	BRANCH,	0xf400,	"brbc"},

/* control flow */
{0,	RJUMP,	0xc000,	"rjmp"},
{0,	RJUMP,	0xd000,	"rcall"},
{0,	XCALL,	0x940c,	"jmp"},
{0,	XCALL,	0x940e,	"call"},
{0,	IJPOP,	0x9409,	"ijmp"},
{0,	IJPOP,	0x9509,	"icall"},
{0,	IJPOP,	0x9419,	"eijmp"},
{0,	IJPOP,	0x9519,	"eicall"},

/* the "no operands at all" instructions */
{0,	NOOP,	0x0000,	"nop"},
{0,	NOOP,	0x9508,	"ret"},
{0,	NOOP,	0x9518,	"reti"},
{0,	NOOP,	0x9588,	"sleep"},
{0,	NOOP,	0x95a8,	"wdr"},
{0,	NOOP,	0x9598,	"break"},
{0,	NOOP,	0x95e8,	"spm"},

/* memory operands */
{0,	LDOP,	0,	"ld"},
{0,	STOP,	0,	"st"},
{0,	LDOPD,	0,	"ldd"},
{0,	STOPD,	0,	"std"},
{0,	LDSOP,	0,	"lds"},
{0,	STSOP,	0,	"sts"},
{0,	LPMOP,	0,	"lpm"},

/* the lo8/hi8/pm operators of the operand grammar */
{0,	LOFN,	0,	"lo8"},
{0,	LOFN,	1,	"hi8"},
{0,	LOFN,	2,	"pm_lo8"},
{0,	LOFN,	3,	"pm_hi8"},
{0,	LOFN,	4,	"pm"},
