#ifndef AVR_SIMPLIFY_INTERNAL_H
#define AVR_SIMPLIFY_INTERNAL_H

#include "avr.h"

/* Internal shared definitions for the AVR simplify pass modules:
 *  analysis.c   instruction effects, private frame slots, CFG, liveness
 *  value.c      value numbering, memory cell tracking, instruction folding
 *  propagate.c  compare simplification, edge learning, jump threading
 *  simplify.c   parameter homes, move hoisting, coalescing, pass driver
 *  slots.c      register promotion, frame slot sharing, dead static removal */

enum value_kind
{
    VAL_OPAQUE,
    VAL_SYMLO, VAL_SYMHI,     /* lo8 and hi8 of sym+k */
    VAL_FRAMELO, VAL_FRAMEHI, /* of the address of frame[k] */
    VAL_ADDLO, VAL_ADDHI,     /* of the 16-bit value b:a plus k */
    VAL_SX,                   /* sign of a */
};

struct value
{
    enum value_kind kind;
    const char* sym;
    int k, a, b;
    int next;
};

#define IS_CONST(v) ((v) < 256)

enum space
{
    SPACE_FRAME,
    SPACE_GLOBAL,
    SPACE_POINTER,
};

struct cell
{
    enum space space;
    const char* sym;
    int k, a, b;
    int value;
};

#define MAXCELLS 48

struct state
{
    int reg[32];
    int stamp[32]; /* when the register got its value */
    struct cell cell[MAXCELLS];
    int cells;
};

typedef ARRAYOF(struct block) avr_block_array_t;

/* Shared pass state */
extern bool avr_s_changed;
extern int avr_s_slot_base;
extern int avr_s_slot_count;
extern avr_block_array_t avr_s_order;
extern struct value* avr_s_values;
extern struct code* avr_s_code;
extern struct state* avr_s_now;
extern int avr_s_clock;

/* analysis.c */
extern bool avr_s_is_volatile_local(struct code* code, int k);
extern bool avr_s_is_private(struct code* code, int k);
extern int avr_s_slot_index(struct code* code, int k);
extern void avr_s_block_liveness(struct code* code, struct block* b);

/* value.c */
extern void avr_s_reset_values(void);
extern int avr_s_fresh(void);
extern void avr_s_set_reg(int r, int value);
extern struct cell* avr_s_find_cell(enum space space, const char* sym, int k,
    int a, int b);
extern void avr_s_best_pair(int* lo, int* hi);
extern void avr_s_use(int* r);
extern bool avr_s_is_local_symbol(const char* sym);
extern void avr_s_visit_insn(struct block* b, int i);

/* propagate.c */
extern void avr_s_propagate(void);

/* simplify.c */
extern void avr_s_note_slot_store(int k, int value);

#endif
