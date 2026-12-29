/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

/*
 * Reformat from the repository root (requires clang-format):
 *
 *     python3 util/LLgen/formatter.py -i lang/basic/src/basic.g
 */

%token ILLEGAL;
%token ASSYM;
%token BASESYM;
%token CALLSYM;
%token CLEARSYM;
%token CLOSESYM;
%token DATASYM;
%token DEFINTSYM;
%token DEFSNGSYM;
%token DEFDBLSYM;
%token DEFSTRSYM;
%token DEFSYM;
%token DIMSYM;
%token ELSESYM;
%token ERRSYM;
%token ERLSYM;
%token ERRORSYM;
%token FIELDSYM;
%token FORSYM;
%token FUNCTION;
%token FUNCTID;
%token INKEYSYM;
%token GETSYM;
%token GOSUBSYM;
%token GOTOSYM;
%token IFSYM;
%token INPUTSYM;
%token LETSYM;
%token LINESYM;
%token LSETSYM;
%token MIDSYM;
%token NEXTSYM;
%token ONSYM;
%token OPENSYM;
%token OPTIONSYM;
%token PRINTSYM;
%token POKESYM;
%token PUTSYM;
%token RANDOMIZESYM;
%token READSYM;
%token REMSYM;
%token RESTORESYM;
%token RETURNSYM;
%token ENDSYM;
%token STOPSYM;
%token STEPSYM;
%token SWAPSYM;
%token THENSYM;
%token TOSYM;
%token TRONOFFSYM;
%token USINGSYM;
%token USRSYM;
%token WHILESYM;
%token WENDSYM;
%token WRITESYM;
/* special tokens */
%token EOLN;
%token INTVALUE;
%token FLTVALUE;
%token DBLVALUE;
%token STRVALUE;
%token UNARYSYM;
%token IDENTIFIER;
%token ANDSYM;
%token ORSYM;
%token IMPSYM;
%token EQVSYM;
%token XORSYM;
%token VARPTR;

/* Those were originally %left */
%token BOOLOP;
%token NOTSYM;
%token RELOP;
%token MODSYM;

/* Some contstant declared as tokens (?) */
%token LESYM;
%token GESYM;
%token NESYM;
%token UNARYMINUS;
%token NLSEP;
%token DYNARRAYID;
%token CHANGESYM;
%token DOSYM;
%token LOOPSYM;
%token UNTILSYM;
%token EXITSYM;
%token BLOCKTHEN;
%token ELSEIFSYM;
%token BLOCKELSE;
%token ENDIFSYM;
%token DECLARESYM;
%token FUNCDEFSYM;
%token SUBDEFSYM;
%token ENDFUNCSYM;
%token ENDSUBSYM;
%token SUBID;
%token SELECTSYM;
%token CASESYM;
%token CASEELSESYM;
%token ENDSELECTSYM;
%token ISSYM;

{
    #define YYDEBUG
    #include <stdlib.h>
    #include <stdio.h>
    #include <stdbool.h>
    #include "bem.h"
    #include "util.h"
    #include "gencode.h"
    #include "eval.h"
    #include "func.h"

    typedef union
    {
        int integer;
        Symbol* Sptr;
        char* cptr;
    } YYSTYPE;

    int basicline;

    int yydebug;

    YYSTYPE yylval;
    YYSTYPE aside_yylval;

    int ival, aside_ival;
    char* dval;
    char* aside_dval;
    char* sval;
    char* aside_sval;
    int in_data = 0; /* set if processing DATA statement */

    char* formatstring; /* formatstring used for printing */
    Symbol* s; /* Symbol dummy */

    #include "yylexp.h"
    #include "llmess.h"
    #include "basic.lex"

    static int is_stmt_sep(int sym)
    {
        return sym == ':';
    }
}

%lexical yylexp;
%start LLparse, programline;

programline
    : INTVALUE
        {
            basicline = ival;
            newblock(ival);
            newemblock(ival);
        }
    stmts EOLN
    | '#' INTVALUE STRVALUE EOLN
    | EOLN
    ;

stmts
    : singlestmt
    [
        %while (is_stmt_sep(LLsymb))
        ':' singlestmt
    ]*
    ;

singlestmt
    {
        int d2;
    }
    : callstmt
    | changestmt
    | clearstmt
    | CLOSESYM closestmt
    | datastmt
    | DECLARESYM
    | defstmt
    | defvarstmt
    | dimstmt
    | dostmt
    | blockelseifstmt
    | BLOCKELSE
        { blockelse(); }
    | ENDIFSYM
        { blockendif(); }
    | selectstmt
    | casestmt
    | CASEELSESYM
        { selectelse(); }
    | ENDSELECTSYM
        { selectend(); }
    | ENDFUNCSYM
        { endfunc(); }
    | ENDSUBSYM
        { endsub(); }
    | ERRORSYM
    expression(&d2)
        { errorstmt(d2); }
    | exitstmt
    | fieldstmt
    | forstmt
    | funcdefstmt
    | getstmt
    | gosubstmt
    | onstmt
    | ifstmt
    | illegalstmt
    | inputstmt
    | letstmt
    | lineinputstmt
    | loopstmt
    | lsetstmt
    | midstmt
    | NEXTSYM nextstmt
    | GOTOSYM INTVALUE
        { gotostmt(ival); }
    | openstmt
    | optionstmt
    | pokestmt
    | printstmt
    | randomizestmt
    | readstmt
    | REMSYM
    | restorestmt
    | returnstmt
    | subdefstmt
    | subcallstmt
    | ENDSYM
        {
            C_loc((arith)0);
            C_cal("_hlt");
            C_asp((arith)BEMINTSIZE);
        }
    | STOPSYM
        { C_cal("_stop"); }
    | swapstmt
    | TRONOFFSYM
        { tronoff = yylval.integer; }
    | whilestmt
    | wendstmt
    | writestmt
    |
    /* EMPTY STATEMENT */
    ;

illegalstmt
    : ILLEGAL
        { illegalcmd(); }
    ;

callstmt
    {
        Symbol* id;
        int i;
    }
    : CALLSYM
    [
        %default IDENTIFIER
            { id = yylval.Sptr; }
        [
            parmlist(&i)
                {
                    C_cal(id->symname);
                    C_asp((arith)(i * BEMPTRSIZE));
                }
            |
            /* empty */
                { C_cal(id->symname); }
        ]
        | SUBID
            { subcall(yylval.Sptr); }
        [
            funccall(&i) ')'
                { subend(i); }
            | /* empty */
                { subend(0); }
        ]
    ]
    ;

subcallstmt
    {
        int i;
    }
    : SUBID
        { subcall(yylval.Sptr); }
    [
        funccall(&i) ')'
            { subend(i); }
        | /* empty */
            { subend(0); }
    ]
    ;

changestmt
    {
        Symbol* s1;
        Symbol* s2;
    }
    : CHANGESYM IDENTIFIER
        { s1 = yylval.Sptr; }
    TOSYM IDENTIFIER
        {
            s2 = yylval.Sptr;
            changestmt(s1, s2);
        }
    ;

dostmt
    {
        int exp;
    }
    : DOSYM
        { dostart(); }
    [
        WHILESYM expression(&exp)
            { dowhile(exp); }
        | UNTILSYM expression(&exp)
            { dountil(exp); }
        | /* empty */
    ]
    ;

loopstmt
    {
        int exp;
    }
    : LOOPSYM
    [
        WHILESYM expression(&exp)
            { loopwhile(exp); }
        | UNTILSYM expression(&exp)
            { loopuntil(exp); }
        | /* empty */
            { loopend(); }
    ]
    ;

exitstmt
    : EXITSYM
    [
        DOSYM
            { exitdo(); }
        | FORSYM
            { exitfor(); }
        | FUNCDEFSYM
            { exitfunc(); }
        | SUBDEFSYM
            { exitsub(); }
    ]
    ;

blockelseifstmt
    {
        int exp;
    }
    : ELSEIFSYM
        { blockelseif_pre(); }
    expression(&exp)
    [
        BLOCKTHEN
        | THENSYM
    ]
        { blockelseif_post(exp); }
    ;

selectstmt
    {
        int exp;
    }
    : SELECTSYM
    expression(&exp)
        { selectstart(exp); }
    ;

casestmt
    : CASESYM
        { selectcase_pre(); }
    caseitem
    [
        ',' caseitem
    ]*
        { selectcase_post(); }
    ;

caseitem
    {
        int exp;
        int exp2;
        int op;
        int sk;
    }
    : ISSYM
    [
        RELOP
            { op = yylval.integer; }
        | '='
            { op = '='; }
    ]
        { select_load(); }
    expression(&exp)
        { select_match_op(exp, op); }
    |
        { select_load(); }
    expression(&exp)
    [
        TOSYM
            {
                sk = select_range_lo(exp);
                select_load();
            }
        expression(&exp2)
            { select_range_hi(exp2, sk); }
        | /* empty */
            { select_match_op(exp, '='); }
    ]
    ;

funcdefstmt
    : FUNCDEFSYM IDENTIFIER
        { startfunc(yylval.Sptr); }
    [
        '('
        [
            idlist
            | /* empty */
        ]
        ')'
    ]?
        { heading(); }
    ;

subdefstmt
    : SUBDEFSYM IDENTIFIER
        { startsub(yylval.Sptr); }
    [
        '('
        [
            idlist
            | /* empty */
        ]
        ')'
    ]?
        { heading(); }
    ;

parmlist(int* ip;)
    {
        int var;
    }
    : '('
    variable(&var)
        { *ip = 1; }
    [
        ','
        variable(&var)
            { *ip = *ip + 1; }
    ]*
    ')'
    ;

clearstmt
    {
        int exp;
    }
    : CLEARSYM
    [
        expression(&exp)
            { C_asp((arith)typesize(exp)); }
    ]?
    [
        ','
        [
            expression(&exp)
                { C_asp((arith)typesize(exp)); }
        ]?
    ]*2
        { warning("statement ignored"); }
    ;

closestmt
    : filelist
    |
    /* empty */
        { C_cal("_closeall"); }
    ;

filelist
    {
        int intv;
    }
    : cross
    intvalue(&intv)
        {
            C_loc((arith)ival);
            C_cal("_clochn");
            C_asp((arith)BEMINTSIZE);
        }
    [
        ',' cross
        intvalue(&intv)
            {
                C_loc((arith)ival);
                C_cal("_clochn");
                C_asp((arith)BEMINTSIZE);
            }
    ]*
    ;

datastmt
    : DATASYM
        {
            datastmt();
            datprintf("%s\n", data_line_buf);
        }
    ;

defstmt
    : DEFSYM
    [
        deffnstmt
        | defusrstmt
    ]
    ;

deffnstmt
    {
        int exp;
    }
    : heading '='
    expression(&exp)
        { endscope(exp); }
    ;

heading
    : FUNCTID
        { newscope(yylval.Sptr); }
    [
        '(' idlist ')'
    ]?
        { heading(); }
    ;

idlist
    : IDENTIFIER
        { dclparm(yylval.Sptr); }
    [
        ',' IDENTIFIER
            { dclparm(yylval.Sptr); }
    ]*
    ;

defvarstmt
    : DEFINTSYM
        { setdefaulttype(INTTYPE); }
    | DEFSNGSYM
        { setdefaulttype(FLOATTYPE); }
    | DEFDBLSYM
        { setdefaulttype(DOUBLETYPE); }
    | DEFSTRSYM
        { setdefaulttype(STRINGTYPE); }
    ;

defusrstmt
    : USRSYM ':'
        { illegalcmd(); }
    ;

dimstmt
    {
        Symbol* symp;
    }
    : DIMSYM
    dimitem(&symp)
    [
        ','
        dimitem(&symp)
    ]*
    ;

dimitem(Symbol** sympp;)
    : arraydcl(sympp)
    ')'
        { dclarray(*sympp); }
    | dynarraydcl(sympp)
    ')'
        { dcldynarray(*sympp); }
    ;

dynarraydcl(Symbol** sympp;)
    {
        int exp;
    }
    : DYNARRAYID
        {
            *sympp = s = yylval.Sptr;
            s->dimensions = 0;
        }
    '(' expression(&exp)
        { conversion(exp, INTTYPE); }
    [
        TOSYM
            { C_asp((arith)BEMINTSIZE); }
        expression(&exp)
            { conversion(exp, INTTYPE); }
    ]?
        {
            C_loc((arith)s->dimensions);
            C_cal("_dimset");
            C_asp((arith)(2 * BEMINTSIZE));
            s->dimensions++;
        }
    [
        ',' expression(&exp)
            { conversion(exp, INTTYPE); }
        [
            TOSYM
                { C_asp((arith)BEMINTSIZE); }
            expression(&exp)
                { conversion(exp, INTTYPE); }
        ]?
            {
                if (s->dimensions < MAXDIMENSIONS)
                {
                    C_loc((arith)s->dimensions);
                    C_cal("_dimset");
                    C_asp((arith)(2 * BEMINTSIZE));
                    s->dimensions++;
                }
                else
                {
                    C_asp((arith)BEMINTSIZE);
                    error("too many dimensions");
                }
            }
    ]*
    ;

arraydcl(Symbol** sympp;)
    : IDENTIFIER
        { *sympp = s = yylval.Sptr; }
    '(' INTVALUE
        {
            s->dimlimit[s->dimensions] = ival;
        }
    [
        TOSYM INTVALUE
            { s->dimlimit[s->dimensions] = ival; }
    ]?
        { s->dimensions++; }
    [
        ',' INTVALUE
            {
                if (s->dimensions < MAXDIMENSIONS)
                    s->dimlimit[s->dimensions] = ival;
                else
                    error("too many dimensions");
            }
        [
            TOSYM INTVALUE
                {
                    if (s->dimensions < MAXDIMENSIONS)
                        s->dimlimit[s->dimensions] = ival;
                }
        ]?
            {
                if (s->dimensions < MAXDIMENSIONS)
                    s->dimensions++;
            }
    ]*
    ;

fieldstmt
    {
        int intv;
    }
    : FIELDSYM cross
    intvalue(&intv)
        { setchannel(ival); }
    ',' fieldlist
        { notyetimpl(); }
    ;

fieldlist
    {
        int intv;
        int var;
    }
    : intvalue(&intv)
    ASSYM
    variable(&var)
    [
        ','
        intvalue(&intv)
        ASSYM
        variable(&var)
    ]*
    ;

forstmt
    {
        int exp;
    }
    : FORSYM IDENTIFIER
        { forinit(yylval.Sptr); }
    '='
    expression(&exp)
        { forexpr(exp); }
    TOSYM
    expression(&exp)
        { forlimit(exp); }
    step
    ;

step
    {
        int exp;
    }
    : STEPSYM
    expression(&exp)
        { forstep(exp); }
    |
    /*EMPTY*/
        {
            C_loc((arith)1);
            forstep(INTTYPE);
        }
    ;

nextstmt
    : [
        IDENTIFIER
            { nextstmt(yylval.Sptr); }
        |
        /* empty */
            { nextstmt((Symbol*)0); }
    ]
    [
        ',' IDENTIFIER
            { nextstmt(yylval.Sptr); }
    ]*
    ;

getstmt
    {
        char* cp;
        int intv;
    }
    : getput(&cp)
    [
        /* empty */
            {
                C_loc((arith)0);
                C_cal(cp);
                C_asp((arith)BEMINTSIZE);
            }
        | ','
        intvalue(&intv)
            {
                C_loc((arith)ival);
                C_cal(cp);
                C_asp((arith)BEMINTSIZE);
            }
    ]
    ;

getput(char** cpp;)
    {
        int intv;
    }
    : GETSYM cross
    intvalue(&intv)
        {
            setchannel(ival);
            *cpp = "$_getrec";
        }
    | PUTSYM cross
    intvalue(&intv)
        {
            setchannel(ival);
            *cpp = "$_putsym";
        }
    ;

gosubstmt
    : GOSUBSYM INTVALUE
        { gosubstmt(ival); }
    ;

returnstmt
    : RETURNSYM
        { returnstmt(); }
    ;

ifstmt
    {
        int exp;
        int d1;
    }
    : IFSYM
    expression(&exp)
    [
        BLOCKTHEN
            { blockifstart(exp); }
        |
            { d1 = ifstmt(exp); }
        thenpart
            { d1 = thenpart(d1); }
        elsepart
            { elsepart(d1); }
    ]
    ;

thenpart
    : THENSYM
    [
        INTVALUE
            { gotostmt(ival); }
        | stmts
    ]
    | GOTOSYM INTVALUE
        { gotostmt(ival); }
    | GOSUBSYM INTVALUE
        { gosubstmt(ival); }
    | printstmt
    | letstmt
    | returnstmt
    | STOPSYM
        { C_cal("_stop"); }
    | ENDSYM
        {
            C_loc((arith)0);
            C_cal("_hlt");
            C_asp((arith)BEMINTSIZE);
        }
    ;

elsepart
    : %prefer
    ELSESYM
    [
        INTVALUE
            { gotostmt(ival); }
        | stmts
    ]
    |
    /* empty */
    ;

inputstmt
    {
        int intv;
    }
    : INPUTSYM
    [
        semiprompt readlist
        | '#'
        intvalue(&intv)
            { setchannel(ival); }
        ',' readlist
    ]
    ;

semiprompt
    {
        int str;
    }
    : semi STRVALUE
        { str = yylval.integer; }
    [
        ';'
            {
                loadstr(str);
                prompt(1);
            }
        | ','
            {
                loadstr(str);
                prompt(0);
            }
        | ':'
            {
                loadstr(str);
                prompt(0);
            }
        |
        /* empty: e.g. INPUT "ENTER N" N */
            {
                loadstr(str);
                prompt(1);
            }
    ]
    |
    /*EMPTY*/
        {
            setchannel(-1);
            C_cal("_qstmark");
        }
    ;

semi
    : ';'
    |
    /* empty */
    ;

letstmt
    {
        int var;
        int exp;
    }
    : LETSYM
    variable(&var)
        { save_address(); }
    '='
    expression(&exp)
        { assign(var, exp); }
    [
        ','
        variable(&var)
            { save_address(); }
        '='
        expression(&exp)
            { assign(var, exp); }
    ]*
    | variable(&var)
        { save_address(); }
    '='
    expression(&exp)
        { assign(var, exp); }
    ;

lineinputstmt
    {
        int var;
        int intv;
    }
    : LINESYM
    [
        INPUTSYM
        [
            '#'
            intvalue(&intv)
                { setchannel(ival); }
            ','
            variable(&var)
                { linestmt(var); }
            [
                ',' variable(&var)
                    { linestmt(var); }
            ]*
            | semiprompt
                { setchannel(-1); }
            variable(&var)
                { linestmt(var); }
            [
                ',' variable(&var)
                    { linestmt(var); }
            ]*
        ]
        | '#'
        intvalue(&intv)
            { setchannel(ival); }
        ','
        variable(&var)
            { linestmt(var); }
    ]
    ;

readlist
    : readelm
    [
        ',' readelm
    ]*
    ;

readelm
    {
        int var;
    }
    : variable(&var)
        { readelm(var); }
    ;

lsetstmt
    {
        int var;
        int exp;
    }
    : LSETSYM
    variable(&var)
    '='
    expression(&exp)
        { notyetimpl(); }
    ;

midstmt
    {
        int exp;
    }
    : MIDSYM '$' midparms '='
    expression(&exp)
        {
            C_cal("_midstmt");
            C_asp((arith)(2 * BEMINTSIZE + 2 * BEMPTRSIZE));
        }
    ;

midparms
    : '(' midfirst midsec midthird ')'
    ;

midfirst
    {
        int exp;
    }
    : expression(&exp)
        { conversion(exp, STRINGTYPE); }
    ;

midsec
    {
        int exp;
    }
    : ','
    expression(&exp)
        { conversion(exp, INTTYPE); }
    ;

midthird
    {
        int exp;
    }
    : ','
    expression(&exp)
        { conversion(exp, INTTYPE); }
    |
    /* empty */
        { C_loc((arith)-1); }
    ;

onstmt
    : ONSYM
    [
        exceptionstmt
        | ongotostmt
    ]
    ;

exceptionstmt
    : ERRORSYM GOTOSYM INTVALUE
        { exceptstmt(ival); }
    ;

ongotostmt
    {
        int exp;
    }
    : expression(&exp)
    [
        GOSUBSYM constantlist
            { ongosubstmt(exp); }
        | GOTOSYM constantlist
            { ongotostmt(exp); }
    ]
    ;

constantlist
    : [
        INTVALUE
            { jumpelm(ival); }
        |
        /* empty slot: fall through */
            { jumpelm(-1); }
    ]
    [
        ','
        [
            INTVALUE
                { jumpelm(ival); }
            |
            /* empty slot: fall through */
                { jumpelm(-1); }
        ]
    ]*
    ;

openstmt
    {
        int exp;
        int ch;
        int modech;
        int reclen;
    }
    : OPENSYM
    [
        ','
            { C_lae_dnam("_iomode", (arith)0); }
        openchannel
        expression(&exp)
            { conversion(exp, STRINGTYPE); }
        [
            /* empty */
                { openstmt(0); }
            | INTVALUE
                { openstmt(ival); }
        ]
        | expression(&exp)
            { conversion(exp, STRINGTYPE); }
        [
            ','
            openchannel
            expression(&exp)
                { conversion(exp, STRINGTYPE); }
            [
                /* empty */
                    { openstmt(0); }
                | ',' INTVALUE
                    { openstmt(ival); }
                | INTVALUE
                    { openstmt(ival); }
            ]
            | FORSYM
            [
                INPUTSYM
                    { modech = 'I'; }
                | IDENTIFIER
                    {
                        modech = (yylval.Sptr && yylval.Sptr->symname)
                            ? yylval.Sptr->symname[0]
                            : 'I';
                    }
            ]
            ASSYM cross
            expression(&ch)
                {
                    conversion(ch, INTTYPE);
                    C_cal("_setchan");
                    C_asp((arith)BEMINTSIZE);
                    C_loc((arith)modech);
                }
            [
                /* empty */
                    { C_loc((arith)0); }
                | FUNCTION
                    {
                        if (yylval.integer != LENSYM)
                            error("LEN expected");
                    }
                '=' expression(&reclen)
                    { conversion(reclen, INTTYPE); }
            ]
                {
                    C_cal("_opnchn2");
                    C_asp((arith)(BEMPTRSIZE + 2 * BEMINTSIZE));
                }
            | ASSYM cross
            expression(&ch)
                {
                    conversion(ch, INTTYPE);
                    C_cal("_setchan");
                    C_asp((arith)BEMINTSIZE);
                    C_loc((arith)'I');
                }
            [
                /* empty */
                    { C_loc((arith)0); }
                | FUNCTION
                    {
                        if (yylval.integer != LENSYM)
                            error("LEN expected");
                    }
                '=' expression(&reclen)
                    { conversion(reclen, INTTYPE); }
            ]
                {
                    C_cal("_opnchn2");
                    C_asp((arith)(BEMPTRSIZE + 2 * BEMINTSIZE));
                }
        ]
    ]
    ;

openchannel
    {
        int ch;
    }
    : cross expression(&ch) ','
        {
            conversion(ch, INTTYPE);
            C_cal("_setchan");
            C_asp((arith)BEMINTSIZE);
        }
    ;

optionstmt
    {
        int intv;
    }
    : OPTIONSYM BASESYM
    intvalue(&intv)
        { optionbase(ival); }
    ;

printstmt
    {
        int plist;
    }
    : PRINTSYM
    file format
    [
        printlist(&plist)
            { if (plist) C_cal("_nl"); }
        | /* empty (e.g. PRINT or PRINT #1,) */
            { C_cal("_nl"); }
    ]
    ;

file
    {
        int exp;
    }
    : '#'
    expression(&exp)
    ','
        {
            conversion(exp, INTTYPE);
            C_cal("_setchan");
            C_asp((arith)BEMINTSIZE);
        }
    | '@'
    expression(&exp)
    [
        ','
        | ';'
    ]
        {
            C_asp((arith)typesize(exp));
            setchannel(-1);
        }
    |
    /* empty */
        { setchannel(-1); }
    ;

format
    {
        int var;
    }
    : USINGSYM
    expression(&var)
        {
            if (var != STRINGTYPE)
                error("string expression expected");
            C_asp((arith)BEMPTRSIZE);
        }
    [
        ';'
        | ','
    ]
    |
    /* empty */
        { formatstring = 0; }
    ;

printlist(int* ip;)
    {
        int exp;
    }
    : [
        expression(&exp)
            {
                printstmt(exp);
                *ip = 1;
            }
        | ','
            {
                zone(1);
                *ip = 0;
            }
        | ';'
            {
                zone(0);
                *ip = 0;
            }
        | NLSEP
            {
                C_cal("_nl");
                *ip = 0;
            }
    ]+
    ;

pokestmt
    {
        int exp1;
        int exp2;
    }
    : POKESYM
    expression(&exp1)
    ','
    expression(&exp2)
        { pokestmt(exp1, exp2); }
    ;

randomizestmt
    {
        int exp;
    }
    : RANDOMIZESYM
    [
        /* empty */
            { C_cal("_randomi"); }
        | expression(&exp)
            {
                conversion(exp, INTTYPE);
                C_cal("_setrand");
                C_asp((arith)BEMINTSIZE);
            }
    ]
    ;

readstmt
    {
        int var;
    }
    : READSYM
        { setchannel(0); }
    variable(&var)
        { readelm(var); }
    [
        ','
        variable(&var)
            { readelm(var); }
    ]*
    ;

restorestmt
    : RESTORESYM
    [
        INTVALUE
            { restore(ival); }
        |
        /* empty */
            { restore(0); }
    ]
    ;

swapstmt
    {
        int var1;
        int var2;
    }
    : SWAPSYM
    variable(&var1)
    ','
    variable(&var2)
        { swapstmt(var1, var2); }
    ;

whilestmt
    {
        int exp;
    }
    : WHILESYM
        { whilestart(); }
    expression(&exp)
        { whiletst(exp); }
    ;

wendstmt
    : WENDSYM
        { wend(); }
    ;

writestmt
    : WRITESYM
    [
        /* empty */
            {
                setchannel(-1);
                C_cal("_wrnl");
            }
        | file writelist
            { C_cal("_wrnl"); }
    ]
    ;

writelist
    {
        int exp;
    }
    : expression(&exp)
        { writestmt(exp, 0); }
    [
        ','
        expression(&exp)
            { writestmt(exp, 1); }
    ]*
    ;

cross
    : '#'
    |
    /* empty */
    ;

intvalue(int* ip;)
    : INTVALUE
        { *ip = yylval.integer; }
    ;

variable(int* ip;)
    {
        Symbol* symp;
        int exp;
    }
    : identifier(&symp)
    [
        %avoid
        /* empty */
            { *ip = loadaddr(symp); }
        | '('
            { newarrayload(symp); }
        expression(&exp)
            { loadarray(exp); }
        [
            ','
            expression(&exp)
                { loadarray(exp); }
        ]*
        ')'
            { *ip = endarrayload(); }
    ]
    | ERRSYM
        {
            C_lae_dnam("_errsym", (arith)0);
            *ip = INTTYPE;
        }
    | ERLSYM
        {
            C_lae_dnam("_erlsym", (arith)0);
            *ip = INTTYPE;
        }
    ;

expression(int* ip;)
    {
        int neg;
    }
    /* NIEUW */
    : expression1(&neg)
        { *ip = neg; }
    [
        IMPSYM
        expression(&neg)
            { *ip = boolop(*ip, neg, IMPSYM); }
    ]?
    ;

expression1(int* ip;)
    {
        int neg;
    }
    : expression2(&neg)
        { *ip = neg; }
    [
        EQVSYM
        expression2(&neg)
            { *ip = boolop(*ip, neg, EQVSYM); }
    ]*
    ;

expression2(int* ip;)
    {
        int neg;
    }
    : expression3(&neg)
        { *ip = neg; }
    [
        XORSYM
        expression3(&neg)
            { *ip = boolop(*ip, neg, XORSYM); }
    ]*
    ;

expression3(int* ip;)
    {
        int neg;
    }
    : expression4(&neg)
        { *ip = neg; }
    [
        ORSYM
        expression4(&neg)
            { *ip = boolop(*ip, neg, ORSYM); }
    ]*
    ;

expression4(int* ip;)
    {
        int neg;
    }
    : negation(&neg)
        { *ip = neg; }
    [
        ANDSYM
        negation(&neg)
            { *ip = boolop(*ip, neg, ANDSYM); }
    ]*
    ;

negation(int* ip;)
    {
        int comp;
    }
    : NOTSYM
    compare(&comp)
        { *ip = boolop(comp, 0, NOTSYM); }
    | compare(ip)
    ;

compare(int* ip;)
    {
        int sum1, sum2, rel;
    }
    : sum(&sum1)
    [
        /* empty */
            { *ip = sum1; }
        | RELOP
            { rel = yylval.integer; }
        sum(&sum2)
            { *ip = relop(sum1, sum2, rel); }
        | '='
        sum(&sum2)
            { *ip = relop(sum1, sum2, '='); }
    ]
    ;

sum(int* ip;)
    {
        int term1;
    }
    : term(&term1)
        { *ip = term1; }
    [
        %while (1)
        '-'
        term(&term1)
            { *ip = plusmin(*ip, term1, '-'); }
        | '+'
        term(&term1)
            { *ip = plusmin(*ip, term1, '+'); }
    ]*
    ;

term(int* ip;)
    {
        int fac1;
    }
    : factor(&fac1)
        { *ip = fac1; }
    [
        '*'
        factor(&fac1)
            { *ip = muldiv(*ip, fac1, '*'); }
        | '\\'
        factor(&fac1)
            { *ip = muldiv(*ip, fac1, '\\'); }
        | '/'
        factor(&fac1)
            { *ip = muldiv(*ip, fac1, '/'); }
        | MODSYM
        factor(&fac1)
            { *ip = muldiv(*ip, fac1, MODSYM); }
    ]*
    ;

factor(int* ip;)
    : '-'
    factor(ip)
        { *ip = negate(*ip); }
    | '+'
    factor(ip)
    | factor1(ip)
    ;

factor1(int* ip;)
    {
        int mant, exp;
    }
    : factor2(&mant)
    [
        /* empty */
            { *ip = mant; }
        | '^'
        factor1(&exp)
            { *ip = power(mant, exp); }
    ]
    ;

factor2(int* ip;)
    {
        int var, func, expl, funcc, exp, intv, funcn, inpt;
        int typetable[10];
    }
    : INTVALUE
        { *ip = loadint(ival); }
    | '('
    expression(&exp)
    ')'
        { *ip = exp; }
    | FLTVALUE
        { *ip = loaddbl(dval); }
    | STRVALUE
        {
            *ip = STRINGTYPE;
            loadstr(yylval.integer);
        }
    | variable(&var)
        {
            *ip = var;
            loadvar(var);
        }
    | INKEYSYM '$'
        {
            C_cal("_inkey");
            C_lfr((arith)BEMPTRSIZE);
            *ip = STRINGTYPE;
        }
    | VARPTR '(' '#'
    intvalue(&intv)
    ')'
        {
            warning("Not supported");
            *ip = INTTYPE;
        }
    | FUNCTION
        { func = yylval.integer; }
    [
        %avoid
        /* empty */
            { *ip = callfcn(func, 0, typetable); }
        | '(' cross
        exprlist(&expl, typetable)
        ')'
            { *ip = callfcn(func, expl, typetable); }
    ]
    | funcname(&funcn)
    [
        %avoid
        /* empty */
            { *ip = fcnend(0); }
        | funccall(&funcc)
        ')'
            { *ip = fcnend(funcc); }
    ]
    | MIDSYM '$' midparms
        {
            C_cal("_mid");
            C_asp((arith)(2 * BEMINTSIZE + BEMPTRSIZE));
            C_lfr((arith)BEMPTRSIZE);
            *ip = STRINGTYPE;
        }
    | INPUTSYM '$' '('
    expression(&exp)
        { conversion(exp, INTTYPE); }
    inputtail(&inpt)
        {
            C_cal("_inpfcn");
            C_asp((arith)(2 * BEMINTSIZE));
            C_lfr((arith)BEMPTRSIZE);
            *ip = STRINGTYPE;
        }
    ;

inputtail(int* ip;)
    {
        int exp;
    }
    : ',' cross
    expression(&exp)
    ')'
        {
            conversion(exp, INTTYPE);
            *ip = INTTYPE;
        }
    | ')'
        {
            C_loc((arith)-1);
            *ip = INTTYPE;
        }
    ;

funcname(int* ip;)
    : FUNCTID
        { *ip = fcncall(yylval.Sptr); }
    ;

funccall(int* ip;)
    {
        int exp;
    }
    : '('
    expression(&exp)
        {
            callparm(0, exp);
            *ip = 1;
        }
    [
        ','
        expression(&exp)
            {
                callparm(*ip, exp);
                *ip = *ip + 1;
            }
    ]*
    ;

identifier(Symbol** ident;)
    : IDENTIFIER
        {
            dcltype(yylval.Sptr);
            *ident = yylval.Sptr;
        }
    ;

exprlist(int* ip; int* typetable;)
    {
        int exp;
    }
    : expression(&exp)
        {
            typetable[0] = exp;
            *ip = 1;
        }
    [
        ','
        expression(&exp)
            {
                typetable[*ip] = exp;
                *ip = *ip + 1;
            }
    ]*
    ;

{
    #ifndef NORCSID
    static char rcs_id[] = "$Id$";
    #endif
}
