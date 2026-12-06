/* REQUIRED PROCEDURES AND FUNCTIONS */

enum
{
    R__UNUSED = 0,

    /* PROCEDURES */
    /* FILE HANDLING */
    R_REWRITE,
    R_PUT,
    R_RESET,
    R_GET,
    R_PAGE,
    R_READ,
    R_READLN,
    R_WRITE,
    R_WRITELN,

    /* DYNAMIC ALLOCATION */
    R_NEW,
    R_DISPOSE,

    /* MISCELLANEOUS PROCEDURE(S) */
    R_HALT,
    R_INC,  /* Turbo Pascal: inc(v), inc(v, n) */
    R_DEC,  /* Turbo Pascal: dec(v), dec(v, n) */
    R_EXIT, /* Turbo Pascal: leave the current routine */
    R_BREAK,    /* Turbo Pascal: leave the innermost loop */
    R_CONTINUE, /* Turbo Pascal: next iteration of the innermost loop */
    R_ASSIGN,   /* Turbo Pascal: assign(f, name) */
    R_CLOSE,    /* Turbo Pascal: close(f) */

    /* TRANSFER */
    R_PACK,
    R_UNPACK,

    /* FUNCTIONS */
    /* ARITHMETIC */
    R_ABS,
    R_SQR,
    R_SIN,
    R_COS,
    R_EXP,
    R_LN,
    R_SQRT,
    R_ARCTAN,

    /* TRANSFER */
    R_TRUNC,
    R_ROUND,

    /* ORDINAL */
    R_ORD,
    R_CHR,
    R_SUCC,
    R_PRED,

    /* BOOLEAN */
    R_ODD,
    R_EOF,
    R_EOLN,

    /* Turbo Pascal strings */
    R_LENGTH,   /* Turbo Pascal: length(s) */
    R_HIGH,     /* Turbo Pascal: high(a), high(t) */
    R_LOW,      /* Turbo Pascal: low(a), low(t) */
};
