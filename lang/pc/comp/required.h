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
    R_RANDOMIZE,/* Turbo Pascal: randomize */
    R_DELETE,   /* Turbo Pascal: delete(s, i, n) */
    R_INSERT,   /* Turbo Pascal: insert(sub, s, i) */
    R_VAL,      /* Turbo Pascal: val(s, v, code) */
    R_STR,      /* Turbo Pascal: str(v, s) */
    R_SETLENGTH,/* Turbo/FPC: setlength(a, n[, m]) / setlength(s, n) */
    R_FILLCHAR, /* Turbo/FPC: fillchar(x, count, val) */
    R_MOVE,     /* Turbo/FPC: move(src, dst, count) */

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
    R_SIZEOF,   /* Turbo Pascal: sizeof(x) */
    R_RANDOM,   /* Turbo Pascal: random, random(n) */
    R_INTTOSTR, /* Turbo Pascal: inttostr(i) */
    R_COPY,     /* Turbo Pascal: copy(s, i, n) */
    R_POS,      /* Turbo Pascal: pos(sub, s) */
    R_UPCASE,   /* Turbo Pascal: upcase(c) / upcase(s) */
    R_LOWERCASE,/* Turbo/FPC: lowercase(c) / lowercase(s) */
    R_STRTOINT, /* Turbo/FPC: strtoint(s) */
    R_CONCAT,   /* Turbo/FPC: concat(s1, s2, ...) */
    R_FLOOR,    /* Turbo/FPC: floor(x) */
    R_CEIL,     /* Turbo/FPC: ceil(x) */
    R_POWER,    /* Turbo/FPC: power(x, y) */
    R_MIN,      /* Turbo/FPC: min(a, b) */
    R_MAX,      /* Turbo/FPC: max(a, b) */
    R_PARAMSTR, /* Turbo Pascal: paramstr(i) */
    R_PARAMCOUNT,/* Turbo Pascal: paramcount */
    R_GETTICKCOUNT64, /* FPC/Delphi: gettickcount64 / gettickcount */
    R_STRTOINTDEF,    /* FPC/Delphi: strtointdef(s, def) */
};
