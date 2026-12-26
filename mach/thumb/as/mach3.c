/*
 * Thumb (ARMv6-M) assembler: keywords.
 *
 * Register numbers follow the architecture: r0-r7 are the low registers and
 * sp, lr, pc are r13, r14 and r15.  `fp` is r7, matching the frame pointer
 * convention of mach/thumb/mcg.
 *
 * The i and f of `cpsid i` / `cpsid f` are keywords, so those two one-letter
 * names are reserved in Thumb assembly (labels are `_name` or `.name` in
 * mcg output, so this does not clash in practice).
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
{0,	REG,	13,	"sp"},
{0,	REG,	14,	"lr"},
{0,	REG,	15,	"pc"},
{0,	REG,	7,	"fp"},

/* the mrs/msr system registers (SYSm field) */
{0,	SPECIAL,	0,	"apsr"},
{0,	SPECIAL,	1,	"iapsr"},
{0,	SPECIAL,	2,	"eapsr"},
{0,	SPECIAL,	3,	"xpsr"},
{0,	SPECIAL,	5,	"ipsr"},
{0,	SPECIAL,	6,	"epsr"},
{0,	SPECIAL,	7,	"iepsr"},
{0,	SPECIAL,	8,	"msp"},
{0,	SPECIAL,	9,	"psp"},
{0,	SPECIAL,	16,	"primask"},
{0,	SPECIAL,	17,	"basepri"},
{0,	SPECIAL,	18,	"basepri_max"},
{0,	SPECIAL,	20,	"control"},

/* shifts */
{0,	SHIFT,	0,	"lsls"},
{0,	SHIFT,	1,	"lsrs"},
{0,	SHIFT,	2,	"asrs"},
{0,	SHIFT,	0,	"lsl"},
{0,	SHIFT,	1,	"lsr"},
{0,	SHIFT,	2,	"asr"},

/* add and subtract: the operand form selects the encoding */
{0,	ADD,	0,	"add"},
{0,	ADDS,	0,	"adds"},
{0,	SUB,	0,	"sub"},
{0,	SUB,	0,	"subs"},
{0,	MOVS,	0,	"movs"},
{0,	MOV,	0,	"mov"},
{0,	CMP,	0,	"cmp"},
{0,	NEG,	0,	"negs"},
{0,	NEG,	0,	"neg"},
{0,	RSBS,	0,	"rsbs"},

/* data processing, register form */
{0,	ALU,	0x0,	"ands"},
{0,	ALU,	0x0,	"and"},
{0,	ALU,	0x1,	"eors"},
{0,	ALU,	0x1,	"eor"},
{0,	ALU,	0x5,	"adcs"},
{0,	ALU,	0x5,	"adc"},
{0,	ALU,	0x6,	"sbcs"},
{0,	ALU,	0x6,	"sbc"},
{0,	ALU,	0x7,	"rors"},
{0,	ALU,	0x7,	"ror"},
{0,	ALU,	0x8,	"tst"},
{0,	ALU,	0x9,	"rsb"},
{0,	ALU,	0xB,	"cmn"},
{0,	ALU,	0xC,	"orrs"},
{0,	ALU,	0xC,	"orr"},
{0,	ALU,	0xD,	"muls"},
{0,	ALU,	0xD,	"mul"},
{0,	ALU,	0xE,	"bics"},
{0,	ALU,	0xE,	"bic"},
{0,	ALU,	0xF,	"mvns"},
{0,	ALU,	0xF,	"mvn"},

/* sign/zero extension and byte reversal */
{0,	EXTEND,	0,	"sxth"},
{0,	EXTEND,	1,	"sxtb"},
{0,	EXTEND,	2,	"uxth"},
{0,	EXTEND,	3,	"uxtb"},
{0,	REV,	0,	"rev"},
{0,	REV,	1,	"rev16"},
{0,	REV,	3,	"revsh"},

/* loads and stores */
{0,	LDST,	0,	"ldr"},
{0,	LDST,	1,	"str"},
{0,	LDST,	2,	"ldrb"},
{0,	LDST,	3,	"strb"},
{0,	LDST,	4,	"ldrh"},
{0,	LDST,	5,	"strh"},
{0,	LDST,	6,	"ldrsb"},
{0,	LDST,	7,	"ldrsh"},

{0,	ADR,	0,	"adr"},

/* stack, hint, exception and system instructions */
{0,	PUSH,	0,	"push"},
/* "!" starts a comment: these always change the base register */
{0,	LDSTM,	0,	"stm"},
{0,	LDSTM,	0,	"stmia"},
{0,	LDSTM,	1,	"ldm"},
{0,	LDSTM,	1,	"ldmia"},
{0,	POP,	0,	"pop"},
{0,	HINT,	0,	"nop"},
{0,	HINT,	1,	"yield"},
{0,	HINT,	2,	"wfe"},
{0,	HINT,	3,	"wfi"},
{0,	HINT,	4,	"sev"},
{0,	BKPT,	0,	"bkpt"},
{0,	SVC,	0,	"svc"},
{0,	CPSI,	0,	"cpsid"},
{0,	CPSI,	1,	"cpsie"},
{0,	CPSF,	0,	"i"},
{0,	CPSF,	1,	"f"},
{0,	MRS,	0,	"mrs"},
{0,	MSR,	0,	"msr"},
{0,	BARRIER,	0x8f5f,	"dmb"},
{0,	BARRIER,	0x8f4f,	"dsb"},
{0,	BARRIER,	0x8f6f,	"isb"},
{0,	ZSY,	0,	"sy"},

/* branches */
{0,	B,	0,	"b"},
{0,	BL,	0,	"bl"},
{0,	BX,	0,	"bx"},
{0,	BLX,	0,	"blx"},
{0,	BCOND,	0x0,	"beq"},
{0,	BCOND,	0x1,	"bne"},
{0,	BCOND,	0x2,	"bcs"},
{0,	BCOND,	0x3,	"bcc"},
{0,	BCOND,	0x4,	"bmi"},
{0,	BCOND,	0x5,	"bpl"},
{0,	BCOND,	0x6,	"bvs"},
{0,	BCOND,	0x7,	"bvc"},
{0,	BCOND,	0x8,	"bhi"},
{0,	BCOND,	0x9,	"bls"},
{0,	BCOND,	0xa,	"bge"},
{0,	BCOND,	0xb,	"blt"},
{0,	BCOND,	0xc,	"bgt"},
{0,	BCOND,	0xd,	"ble"},
{0,	BCOND,	0x2,	"bhs"},
{0,	BCOND,	0x3,	"blo"},

/* directives */
{0,	LTORG,	0,	".ltorg"},
{0,	THUMBFUNC,	0,	".thumb_func"},
