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
    R_CHANGE,         /* Turbo51: change(s, e), e in or out of s */
    R_BCD,            /* Turbo51: bcd(b), 0..99 to packed BCD */
    R_OFS,            /* Turbo51: ofs(T.f[i]), a field's offset in a record type */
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
    /* Wave 12 builtins */
    R_FINALIZE,       /* System: finalize(v) */
    R_MARK,           /* UCSD/Turbo: mark(p) */
    R_RELEASE,        /* UCSD/Turbo: release(p) */
    R_INTTOBIN,       /* StrUtils: inttobin(v, digits) / binstr */
    R_DEC2NUMB,       /* StrUtils: dec2numb(v, len, base) */
    R_HEX2DEC,        /* StrUtils: hex2dec(s) */
    R_OCTSTR,         /* System: octstr(v, digits) */
    R_REVERSESTRING,  /* StrUtils: reversestring(s) */
    R_ANSIREPLACESTR, /* StrUtils: ansireplacestr(s, old, new) */
    R_ANSIREPLACETEXT,/* StrUtils: ansireplacetext(s, old, new) */
    R_COMPARETEXT,    /* SysUtils: comparetext(a, b) */
    R_SAMETEXT,       /* SysUtils: sametext(a, b) */
    R_COMPARESTR,     /* SysUtils: comparestr(a, b) */
    R_SAMESTR,        /* SysUtils: samestr(a, b) */
    R_QUOTEDSTR,      /* SysUtils: quotedstr(s) */
    R_DELCHARS,       /* StrUtils: delchars(s, ch) */
    R_PADLEFT,        /* StrUtils: padleft(s, len[, ch]) / addchar */
    R_PADRIGHT,       /* StrUtils: padright(s, len[, ch]) / addcharr */
    R_RPOS,           /* StrUtils: rpos(sub, s) */
    R_COUNTCHAR,      /* StrUtils: countchar(s, ch) */
    R_STRLEN,         /* SysUtils/Strings: strlen(p) */
    R_SUBSTR,         /* ISO 10206: substr(s, i[, n]) */
    R_INDEX,          /* ISO 10206: index(s, sub) */
    R_BOOLTOSTR,      /* SysUtils: booltostr(b[, usewords]) */
    R_STRTOBOOL,      /* SysUtils: strtobool(s) */
    R_FLOATTOSTRF,    /* SysUtils: floattostrf(v, fmt, prec, digits) */
    R_STRTOFLOATDEF,  /* SysUtils: strtofloatdef(s, def) */
    R_TRYSTRTOFLOAT,  /* SysUtils: trystrtofloat(s, v) */
    R_RANDOMRANGE,    /* Math: randomrange(lo, hi) */
    R_RANDG,          /* Math: randg(mean, stddev) */
    R_FMOD,           /* Math: fmod(a, b) */
    R_POPCNT,         /* System: popcnt(v) */
    R_HI,             /* System: hi(v) */
    R_LO,             /* System: lo(v) */
    R_SWAP,           /* System: swap(v) */
    R_SWAPENDIAN,     /* System: swapendian(v) */
    R_NTOBE,          /* System: ntobe / beton */
    R_NTOLE,          /* System: ntole / leton */
    R_IFTHEN,         /* Math/StrUtils: ifthen(cond, a, b) */
    R_INRANGE,        /* Math: inrange(v, lo, hi) */
    R_ENSURERANGE,    /* Math: ensurerange(v, lo, hi) */
    R_HYPOT,          /* Math: hypot(x, y) */
    R_COSH,           /* Math: cosh(x) */
    R_SINH,           /* Math: sinh(x) */
    R_TANH,           /* Math: tanh(x) */
    R_LOGN,           /* Math: logn(base, x) */
    R_ISNAN,          /* Math: isnan(x) */
    R_ISINFINITE,     /* Math: isinfinite(x) */
    R_ISLEAPYEAR,     /* SysUtils: isleapyear(y) */
    R_GETDATE,        /* Dos: getdate(y, m, d, dow) */
    R_GETTIME,        /* Dos: gettime(h, m, s, s100) */
    R_DAYSBETWEEN,    /* DateUtils: daysbetween(a, b) */
    R_WEEKSINYEAR,    /* DateUtils: weeksinyear(y) */
    R_STRTODATE,      /* SysUtils: strtodate(s) */
    R_SCANDATETIME,   /* DateUtils: scandatetime(fmt, s) */
    R_GETTIMESTAMP,   /* ISO 10206: gettimestamp(ts) */
    R_CLOCK,          /* GPC/C: clock */
    R_CRTNOOP,        /* Crt: textcolor/textbackground/textmode/normvideo/clreol/window */
    R_WHEREXY,        /* Crt: wherex / wherey */
    R_FILESIZE,       /* System: filesize(f) */
    R_FILEPOS,        /* System: filepos(f) */
    R_SEEK,           /* System: seek(f, pos) */
    R_TRUNCATE,       /* System: truncate(f) */
    R_GETTEMPFILENAME,/* SysUtils: gettempfilename */
    R_EXECUTEPROCESS, /* SysUtils: executeprocess(cmd[, args]) */
    R_GETENV,         /* SysUtils: getenvironmentvariable(name) */
    /* Internal dispatch IDs for Exception and TStringList methods/properties */
    R_EXC_CREATE,     /* Exception.Create(msg) */
    R_TSL_CREATE,     /* TStringList.Create */
    R_TSL_FREE,       /* sl.Free / sl.Destroy */
    R_TSL_CLEAR,      /* sl.Clear */
    R_TSL_SORT,       /* sl.Sort */
    R_TSL_ADD,        /* sl.Add(s) / sl.Append(s) */
    R_TSL_DELETE,     /* sl.Delete(i) */
    R_TSL_INDEXOF,    /* sl.IndexOf(s) */
    R_TSL_FIND,       /* sl.Find(s, idx) */
    R_TSL_LOAD,       /* sl.LoadFromFile(fn) */
    R_TSL_SAVE,       /* sl.SaveToFile(fn) */
    R_TSL_GET,        /* sl.Strings[i] / sl[i] read */
    R_TSL_SET,        /* sl.Strings[i] / sl[i] write */
    R_TSL_GETTEXT,    /* sl.Text read */
    R_TSL_SETTEXT,    /* sl.Text write */
    R_TSL_GETCOMMA,   /* sl.CommaText read */
    R_TSL_SETCOMMA,   /* sl.CommaText write */
    R_TSL_GETDELIM,   /* sl.DelimitedText read */
    R_TSL_SETDELIM,   /* sl.DelimitedText write */
    /* Wave 13 builtins & methods */
    R_BITSIZEOF,      /* FPC: bitsizeof(x) = sizeof(x) * 8 */
    R_CARD,           /* ISO 10206: card(set) */
    R_STR_EQ,         /* ISO 10206: EQ(a, b) */
    R_STR_NE,         /* ISO 10206: NE(a, b) */
    R_STR_LT,         /* ISO 10206: LT(a, b) */
    R_STR_LE,         /* ISO 10206: LE(a, b) */
    R_STR_GT,         /* ISO 10206: GT(a, b) */
    R_STR_GE,         /* ISO 10206: GE(a, b) */
    R_COMPAREBYTE,    /* System: comparebyte(a, b, len) */
    R_FORMATFLOAT,    /* SysUtils: formatfloat(fmt, val) */
    R_COMPAREVALUE,   /* Math: comparevalue(a, b) */
    R_ISVALIDDATE,    /* DateUtils: isvaliddate(y, m, d) */
    R_EXTDIR,         /* SysUtils: extractfiledir(s) */
    R_EXTPATH,        /* SysUtils: extractfilepath(s) */
    R_EXTNAME,        /* SysUtils: extractfilename(s) */
    R_EXTEXT,         /* SysUtils: extractfileext(s) */
    R_CHGEXT,         /* SysUtils: changefileext(s, ext) */
    R_CONCATPATHS,    /* SysUtils: concatpaths(arr) */
    R_FILEGETATTR,    /* SysUtils: filegetattr(s) */
    R_FINDFIRST,      /* Dos/SysUtils: findfirst(pat, attr, rec) */
    R_FINDNEXT,       /* Dos/SysUtils: findnext(rec) */
    R_FINDCLOSE,      /* SysUtils: findclose(rec) */
    R_TSL_ADDDELIM,   /* sl.AddDelimitedText(s) */
    R_TSL_ADDSTRINGS, /* sl.AddStrings(arr) */
    R_TSL_CSORT,      /* sl.CustomSort(@cmp) */
    R_TSL_TOARR,      /* sl.ToStringArray */
    R_TSL_INSERT,     /* sl.Insert(i, s) */
    R_TSL_EXCH,       /* sl.Exchange(i, j) */
    R_TLST_CREATE,    /* TList.Create */
    R_TLST_FREE,      /* list.Free / Destroy */
    R_TLST_CLEAR,     /* list.Clear */
    R_TLST_ADD,       /* list.Add(p) */
    R_TLST_INSERT,    /* list.Insert(i, p) */
    R_TLST_DELETE,    /* list.Delete(i) */
    R_TLST_EXCH,      /* list.Exchange(i, j) */
    R_TLST_FIRST,     /* list.First */
    R_TLST_LAST,      /* list.Last */
    R_TLST_INDEXOF,   /* list.IndexOf(p) */
    R_TLST_GET,       /* list.Items[i] / list[i] read */
    R_TLST_SET,       /* list.Items[i] / list[i] write */
    R_STR_SPLIT,      /* s.Split(seps[, opts]) */
    R_STR_JOIN,       /* string.Join(sep, arr) */
    R_MAXVALUE,       /* Math: maxvalue(arr) / maxintvalue */
    R_MINVALUE,       /* Math: minvalue(arr) / minintvalue */
    R_SUMOFSQUARES    /* Math: sumofsquares(arr) / sumofsquares(ptr, n) */
};
