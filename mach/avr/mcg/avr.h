#ifndef AVR_H
#define AVR_H

#include "mcg.h"

/* The AVR back end after register allocation.
 *
 * The table and platform.c do not print AVR instructions.  They print pseudo
 * operations on 8, 16 and 32-bit values (expand.c lists them), and
 * platform_emit_procedure() reads that text into the structures below:
 *
 *  expand.c    pseudo operations to single-byte instructions and a flow graph
 *  analysis.c  instruction effects, private frame slots, flow graph, liveness
 *  value.c     value numbering, cell tracking, instruction folding
 *  propagate.c compare simplification, edge learning, jump threading
 *  simplify.c  parameter homes, move hoisting, register coalescing, driver
 *  slots.c     register promotion, frame slot sharing, dead static removal
 *  lower.c     frame or no frame, stack arguments, pointers, compares
 *  outline.c   sequences that a module repeats
 *  layout.c    tail merging, block order, branch sizes, printing
 *
 * NOTES-AVR.md section 23 describes the design. */

typedef uint64_t regset_t;

#define R(r) ((regset_t)1 << (r))
#define PAIR(r) ((regset_t)3 << (r))
#define FLAG_C ((regset_t)1 << 32)
#define FLAG_Z ((regset_t)1 << 33) /* Z, N, V and S */
#define FLAGS (FLAG_C | FLAG_Z)
#define ALLREGS ((regset_t)0xffffffff)

/* A called function may change everything but these and Y. */
#define SAVED_REGS (PAIR(2) | PAIR(4) | PAIR(10) | PAIR(12) | PAIR(14))
#define VOLATILE_REGS (ALLREGS & ~(SAVED_REGS | PAIR(28)))

enum op
{
    OP_NONE,

    /* Moves and constants.  The label forms hold lo8 or hi8 of sym+k. */
    OP_MOV,  /* d = s */
    OP_MOVW, /* d, d+1 = s, s+1 */
    OP_LDI,  /* d = k */
    OP_LDLO, /* d = lo8(sym+k) */
    OP_LDHI, /* d = hi8(sym+k) */

    /* Memory.  Frame offsets are relative to the EM frame base: locals are
     * negative and the first parameter is at 4. */
    OP_LDF,  /* d = frame[k] */
    OP_STF,  /* frame[k] = s */
    OP_LEAF, /* d:d2 = address of frame[k] */
    OP_LDG,  /* d = [sym+k]; sym is NULL for an absolute address */
    OP_STG,  /* [sym+k] = s */
    OP_LDP,  /* d = [p:p2+k] */
    OP_STP,  /* [p:p2+k] = s */
    OP_LDZ,  /* d = Z[k] */
    OP_STZ,  /* Z[k] = s */
    OP_LDY,  /* d = Y[k] */
    OP_STY,  /* Y[k] = s */
    OP_LDX,  /* d = [X] */
    OP_STX,  /* [X] = s */
    OP_LDXP, /* d = [X+] */
    OP_STXP, /* [X+] = s */
    OP_SBI,  /* set bit d of I/O register k */
    OP_CBI,

    /* The stack. */
    OP_PUSH, /* s */
    OP_POP,  /* d */
    OP_ASP,  /* SP += k */
    OP_GETSPZ, /* Z = SP */
    OP_GETSP, /* d:d2 = SP+1 */
    OP_SETSP, /* SP = s:s2-1 */
    OP_ADDSP, /* SP += s:s2 */
    OP_SUBSP, /* SP -= s:s2 */
    OP_GETFP, /* d:d2 = frame base, for use outside this procedure */
    OP_SETFP, /* Y = s:s2 */
    OP_ENTER, /* save Y and make a frame of k bytes */

    /* Arithmetic.  Only a carry chain or a branch reads the flags. */
    OP_ADDW, /* d:d2 += k */
    OP_ADD,
    OP_ADC,
    OP_SUB,
    OP_SBC,
    OP_AND,
    OP_OR,
    OP_EOR,
    OP_SUBI,
    OP_SBCI,
    OP_ANDI,
    OP_ORI,
    OP_COM,
    OP_NEG,
    OP_INC,
    OP_DEC,
    OP_SWAP,
    OP_LSL,
    OP_ROL,
    OP_LSR,
    OP_ROR,
    OP_ASR,
    OP_SX,  /* d = 0 or 0xff, the sign of s */
    OP_MUL, /* r1:r0 = d * s */

    /* Flags for the branch that ends the block. */
    OP_CP,
    OP_CPC,
    OP_CPI,
    OP_TST,
    OP_ADIW, /* d:d2 += k, flags wanted */

    OP_CALL,  /* sym */
    OP_ICALL, /* s:s2 is a byte address */
};

struct insn
{
    enum op op;
    int d, d2;       /* written, or both read and written */
    int s, s2;       /* read */
    int k;
    const char* sym;
    regset_t live;   /* registers and flags live after it */
};

enum cond
{
    CC_EQ, CC_NE,
    CC_LT, CC_GE, CC_LTU, CC_GEU,
    CC_LE, CC_GT, CC_LEU, CC_GTU,
    CC_MI, CC_PL,
    CC_BS, CC_BC, /* bit k of a[0] is set or clear; no flags */
};

enum term
{
    TERM_NONE,
    TERM_JMP,   /* to t */
    TERM_CMP,   /* compare a with b or k; to t if cc, otherwise to f */
    TERM_BR,    /* the flags are set; to t if cc, otherwise to f */
    TERM_RET,
    TERM_IJMP,  /* gto: jump to byte address a[0]:a[1] */
    TERM_JSYM,  /* jump to another module's label, or a tail call */
};

struct block
{
    ARRAYOF(char) labels;
    int id;
    bool pinned;     /* its address is taken */

    struct insn* code;
    int count;
    int max;

    enum term term;
    enum cond cc;
    int width;       /* of a compare, in bytes */
    int a[4];
    int b[4];
    bool isconst;    /* compare with k */
    uint32_t k;
    struct block* t;
    struct block* f;
    const char* sym; /* TERM_JSYM */
    const char* tname; /* targets while reading */
    const char* fname;

    /* Set by the passes that need them. */
    ARRAYOF(struct block) prevs;
    regset_t livein, liveout;
    uint8_t* slotin;  /* live private frame bytes */
    uint8_t* slotout;
    int depth;        /* bytes pushed at the start, or -1 */
    int order;
    int address;
    int size;
    int jump;         /* encoding of the final jump, see layout.c */
    bool visited;
    bool placed;
    struct block* twin; /* the best block to merge the end with */
    int twin_gain;
    int twin_count;
    bool changed;
    void* state;
    void* endstate;
};

struct range
{
    int start, end;
};

struct code
{
    const char* name;
    ARRAYOF(struct block) blocks; /* the first one is the entry */
    struct block* entry;
    int nextid;

    int locals;       /* bytes, below the frame base */
    int spills;       /* bytes, below the locals */
    ARRAYOF(struct range) private; /* frame bytes without an address */
    ARRAYOF(struct range) vlocals; /* frame bytes that are volatile */

    bool has_volatile; /* memory accesses may be volatile */
    bool uses_fp;      /* the frame base leaves this procedure */
    bool uses_sp;      /* explicit stack pointer arithmetic */
    bool addresses_frame;
    int retwidth;      /* bytes of result in the return register */

    /* Decided in lower.c. */
    bool framed;
    bool helpers;     /* .enter and .leave */
    bool lowered;
    int framesize;
    bool saves;       /* all of SAVED_REGS on entry */
    int size;
    int cost;         /* the size, as avr_lower judges it */
};

/* expand.c */
extern struct code* avr_expand(const char* name, char* text);
extern struct block* avr_new_block(struct code* code);
extern struct insn* avr_add(struct block* bb, enum op op, int d, int s, int k);
extern struct insn* avr_insert(struct block* bb, int index, enum op op,
    int d, int s, int k);
extern void avr_remove(struct block* bb, int index);
extern struct code* avr_copy(struct code* code);
extern struct insn* avr_add_adjust(struct block* bb, int d, int d2, int k);

/* simplify.c */
extern void avr_effects(const struct insn* insn, regset_t* uses, regset_t* defs);
extern int avr_stack_effect(const struct insn* insn, bool* known);
extern regset_t avr_term_uses(struct code* code, struct block* bb);
extern void avr_find_prevs(struct code* code);
extern void avr_liveness(struct code* code);
extern void avr_flow(struct code* code);
extern void avr_simplify(struct code* code);
extern bool avr_use_registers(struct code* code, int price);
extern void avr_share_slots(struct code* code);
extern bool avr_remove_dead_static(struct code** codes, int count);

/* lower.c */
extern struct code* avr_lower(struct code* code);

/* layout.c */
extern int avr_insn_size(struct code* code, const struct insn* insn);
extern void avr_layout(struct code* code);
extern void avr_merge_tails(struct code* code);
extern bool avr_same_insn(const struct insn* a, const struct insn* b);
extern void avr_print(struct code** codes, int count);

/* outline.c */
extern int avr_outline(struct code** codes, int count, int max);

/* verify.c */
extern void avr_verify(struct code* code, const char* stage);

#endif

/* vim: set sw=4 ts=4 expandtab : */
