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
    R_FORMAT,         /* FPC/Delphi: format(fmt, [args...]) */
    R_FRAC,           /* Turbo/FPC: frac(x) */
    R_INT,            /* Turbo/FPC: int(x) */
    R_ARCTAN2,        /* Math: arctan2(y, x) */
    R_LOG10,          /* Math: log10(x) */
    R_LOG2,           /* Math: log2(x) */
    R_ERASE,          /* Turbo/FPC: erase(f) */
    R_INTTOHEX,       /* SysUtils: inttohex(v, digits) */
    R_FLOATTOSTR,     /* SysUtils: floattostr(x) */
    R_STRTOFLOAT,     /* SysUtils: strtofloat(s) */
    R_TRIM,           /* SysUtils: trim(s) */
    R_TRIMLEFT,       /* SysUtils: trimleft(s) */
    R_TRIMRIGHT,      /* SysUtils: trimright(s) */
    R_STRINGOFCHAR,   /* System: stringofchar(c, n) */
    R_DUPESTRING,     /* StrUtils: dupestring(s, n) */
    R_NUMB2USA,       /* StrUtils: numb2usa(s) */
    R_NOW,            /* SysUtils: now */
    R_ENCODEDATE,     /* SysUtils: encodedate(y, m, d) */
    R_INCLUDE,        /* FPC/Delphi: include(s, e) */
    R_EXCLUDE,        /* FPC/Delphi: exclude(s, e) */
    R_ASSIGNED,       /* FPC/Delphi: assigned(p) */
    R_GETMEM,         /* Turbo/FPC: getmem(p, size) */
    R_FREEMEM,        /* Turbo/FPC: freemem(p[, size]) */
    R_TRYSTRTOINT,    /* SysUtils: trystrtoint(s, v) */
    R_FILEEXISTS,     /* SysUtils: fileexists(name) */
    R_BSF,            /* System: bsfdword / bsfqword */
    R_BSR,            /* System: bsrdword / bsrqword */
    R_SIGN,           /* Math: sign(x) */
    R_SINCOS,         /* Math: sincos(x, s, c) */
    R_FILLWORD,       /* System: fillword(x, count, val) */
    R_APPEND,         /* Turbo/FPC: append(f) */
    R_CLRSCR,         /* Crt: clrscr */
    R_GOTOXY,         /* Crt: gotoxy(x, y) */
    R_POSEX,          /* StrUtils: posex(sub, s[, offset]) */
    R_WRITESTR,       /* ISO 10206 / FPC: writestr(s, ...) */
    R_READSTR,        /* ISO 10206 / FPC: readstr(s, ...) */
    R_DATE,           /* SysUtils: date */
    R_TIME,           /* SysUtils: time */
    R_DAYOFWEEK,      /* SysUtils: dayofweek(dt) */
    R_DECODEDATE,     /* SysUtils: decodedate(dt, y, m, d) */
    R_DECODETIME,     /* SysUtils: decodetime(dt, h, m, s, ms) */
    R_ENCODETIME,     /* SysUtils: encodetime(h, m, s, ms) */
    R_FORMATDATETIME, /* SysUtils: formatdatetime(fmt, dt) */
    R_DEGTORAD,       /* Math: degtorad(x) */
    R_RADTODEG,       /* Math: radtodeg(x) */
    R_ARCSIN,         /* Math: arcsin(x) */
    R_ARCCOS,         /* Math: arccos(x) */
    R_TAN,            /* Math: tan(x) */
    R_INTPOWER,       /* Math: intpower(x, n) */
    R_SUM,            /* Math: sum(arr) */
    R_IORESULT,       /* Turbo/FPC: ioresult */
    R_FILLDWORD,      /* System: filldword(x, count, val) */
    R_RENAME,         /* Turbo/FPC: rename(f, newname) */
    R_KEYPRESSED,     /* Crt: keypressed */
    R_DELAY,          /* Crt: delay(ms) */
    R_DIVMOD,         /* Math: divmod(a, b, var q, var r) */
    R_READKEY,        /* Crt: readkey */
    R_SETTEXTBUF,     /* Turbo/FPC: settextbuf(f, buf[, size]) */
    R_STRINGREPLACE,  /* SysUtils: stringreplace(s, old, new, flags) */
    R_LEFTSTR,        /* StrUtils: leftstr(s, count) */
    R_RIGHTSTR,       /* StrUtils: rightstr(s, count) */
};
