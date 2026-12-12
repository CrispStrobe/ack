/*
 * Reformat from the repository root (requires clang-format):
 *
 *     python3 util/LLgen/formatter.py -i lang/pc/comp/statement.g
 */

/* S T A T E M E N T S */
{
    #include <string.h>
    #include "parameters.h"
    #include <alloc.h>
    #include <em.h>
    #include <stb.h>

    #include "LLlex.h"
    #include "chk_expr.h"
    #include "def.h"
    #include "desig.h"
    #include "f_info.h"
    #include "idf.h"
    #include "main.h"
    #include "misc.h"
    #include "node.h"
    #include "scope.h"
    #include "type.h"
    #include "body.h"
    #include "code.h"
    #include "error.h"
    #include "readwrite.h"
    #include "casestat.h"
    #include "tmpvar.h"
    #include "label.h"
    #include "lookup.h"
    #include "required.h"
    #include "oop.h"

    int slevel = 0; /* nesting level of statements */

    /* The ISO 10206 "otherwise" of a case statement is an ordinary
     * identifier to the scanner; recognize it only where a case label
     * could start.
     */
    static int is_otherwise(void)
    {
        return !options['s'] && dot.tk_symb == IDENT && !strcmp(dot.TOK_IDF->id_text, "otherwise");
    }

    static int is_declared_ident(struct idf* id)
    {
        struct scopelist* sc = CurrVis;
        while (sc)
        {
            if (lookup(id, sc->sc_scope, D_INUSE))
                return 1;
            sc = nextvisible(sc);
        }
        return 0;
    }

    static int is_try_start(void)
    {
        return !options['s'] && dot.tk_symb == IDENT
            && !strcmp(dot.TOK_IDF->id_text, "try")
            && !is_declared_ident(dot.TOK_IDF);
    }

    static int is_raise_start(void)
    {
        return !options['s'] && dot.tk_symb == IDENT
            && !strcmp(dot.TOK_IDF->id_text, "raise")
            && !is_declared_ident(dot.TOK_IDF);
    }

    static int is_on_start(void)
    {
        return !options['s'] && dot.tk_symb == IDENT
            && !strcmp(dot.TOK_IDF->id_text, "on");
    }

    /* Return R_READ/R_READLN/R_WRITE/R_WRITELN if nd resolves to the
     * predefined standard I/O procedure, or 0 if shadowed or unrelated.
     */
    static int std_io_kind(struct node* nd)
    {
        struct scopelist* sc = CurrVis;
        struct def* df = 0;

        while (sc)
        {
            df = lookup(nd->nd_IDF, sc->sc_scope, D_INUSE);
            if (df)
                break;
            sc = nextvisible(sc);
        }
        if (df && df->df_kind == D_PROCEDURE && df->df_type == std_type)
        {
            int req = df->df_value.df_reqname;
            if (req == R_READ || req == R_READLN || req == R_WRITE || req == R_WRITELN
                || (!options['s'] && (req == R_WRITESTR || req == R_READSTR || req == R_STR)))
                return req;
        }
        return 0;
    }
}


/* ISO section 6.8.3.2, p. 128 */
CompoundStatement
    : BEGIN StatementSequence END
    |
    /* Turbo51: asm ... end (LLlex.c asm_text; lookup.c CodeAsm) */
    ASMTEXT
        { CodeAsm(dot.tk_data.tk_str, (unsigned int)dot.tk_lineno); }
    ;

/* ISO section 6.8.3.1, p. 128 */
StatementSequence
    : Statement
    [
        %persistent
        ';' Statement
    ]*
        { chk_labels(slevel + 1); }
    ;

/* ISO section 6.8.1, p. 126 */
Statement
    {
        struct node* nd;
    }
    :
        { slevel++; }
    [
        IntLabel(&nd)
        ':'
            { if (nd) DefLabel(nd, slevel); }
    ]?
        {
            if (!options['L'])
                C_lin((arith)dot.tk_lineno);
    #ifdef DBSYMTAB
            if (options['g'])
            {
                static int ms_lineno;

                if (ms_lineno != dot.tk_lineno)
                {
                    C_ms_std((char*)0, N_SLINE, (int)dot.tk_lineno);
                    ms_lineno = dot.tk_lineno;
                }
            }
    #endif /* DBSYMTAB */
        }
    [
        SimpleStatement
        | StructuredStatement
    ]
        { slevel--; }
    ;

/* ISO section 6.8.2.1, p. 126 */
SimpleStatement
    {
        struct node *pnd, *expp;
        unsigned short line;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     * Note : the grammar states : AssignmentStatement |
     *				ProcedureStatement | ...
     * In order to add assertions, there is an extra entry, which gives
     * a conflict. This conflict is then resolved using an %if clause.
     */
    EmptyStatement
    | GotoStatement
    |
    /* Evidently this is the beginning of the changed part
     */
    %if (!options['s'] && !strcmp(dot.TOK_IDF->id_text, "assert"))
    IDENT
        { line = LineNumber; }
    Expression(&expp)
        {
            AssertStat(expp, line);
            FreeNode(expp);
        }
    |
    %if (is_try_start())
    TryStatement
    |
    %if (is_raise_start())
    IDENT
        { expp = NULLNODE; }
    Expression(&expp)?
        {
            CodeRaise(expp);
            if (expp)
                FreeNode(expp);
        }
    |
    /* Turbo Pascal / Delphi: inherited [Method [(args)]] (oop.c) */
    %if (!options['s'] && !strcmp(dot.TOK_IDF->id_text, "inherited"))
    IDENT
        {
            pnd = NULLNODE;
            expp = NULLNODE;
        }
    [
        IDENT
            { pnd = MkLeaf(Name, &dot); }
        ActualParameterList(&expp)?
    ]?
        {
            pnd = oop_inherited(pnd, expp);
            if (pnd)
            {
                ProcStat(pnd);
                if (!err_occurred)
                {
                    CodeCall(pnd);
                    if (pnd->nd_type)
                        C_asp(IsConstructed(pnd->nd_type)
                            ? pointer_size
                            : (pnd->nd_type->tp_size < word_size
                               ? word_size : pnd->nd_type->tp_size));
                }
                FreeNode(pnd);
            }
        }
    | IDENT
        { pnd = MkLeaf(Name, &dot); }
    [
        %default
        [
            %default
            BECOMES
            | '='
                { error("':=' expected instead of '='"); }
        ]
        Expression(&expp)
            { AssignStat(pnd, expp); }
        |
        NonEmptyVarTail(&pnd)
        [
            %default
            [
                %default
                BECOMES
                | '='
                    { error("':=' expected instead of '='"); }
            ]
            Expression(&expp)
                { AssignStat(pnd, expp); }
            |
                {
                    if (options['s'])
                        error("call after field/element selection is not standard Pascal");
                    pnd = MkNode(Call, pnd, NULLNODE, &dot);
                }
            ActualParameterList(&(pnd->nd_right))?
                {
                    ProcStat(pnd);
                    if (!err_occurred)
                    {
                        CodeCall(pnd);
                        if (pnd->nd_type)
                        {
                            arith rsz = IsConstructed(pnd->nd_type)
                                ? pointer_size
                                : (pnd->nd_type->tp_size < word_size
                                   ? word_size : pnd->nd_type->tp_size);
                            C_asp(rsz);
                        }
                    }
                    FreeNode(pnd);
                }
        ]
        |
        /* Turbo Pascal / FPC identifier label prefix: done: stmt */
        ':'
            {
                if (options['s'])
                {
                    error("identifier label is not standard Pascal");
                    FreeNode(pnd);
                }
                else
                    DefLabel(pnd, slevel);
            }
        [
            SimpleStatement
            | StructuredStatement
        ]
        |
            [
                %if (std_io_kind(pnd) == R_READ)
                    {
                        (void)lookfor(pnd, CurrVis, 0);
                        FreeNode(pnd);
                        pnd = NULLNODE;
                    }
                ReadParameterList(&pnd)
                    {
                        ChkRead(pnd);
                        FreeNode(pnd);
                    }
                | %if (std_io_kind(pnd) == R_READLN)
                    {
                        (void)lookfor(pnd, CurrVis, 0);
                        FreeNode(pnd);
                        pnd = NULLNODE;
                    }
                ReadParameterList(&pnd)?
                    {
                        ChkReadln(pnd);
                        FreeNode(pnd);
                    }
                | %if (std_io_kind(pnd) == R_WRITE)
                    {
                        (void)lookfor(pnd, CurrVis, 0);
                        FreeNode(pnd);
                        pnd = NULLNODE;
                    }
                WriteParameterList(&pnd)
                    {
                        ChkWrite(pnd);
                        FreeNode(pnd);
                    }
                | %if (std_io_kind(pnd) == R_WRITELN)
                    {
                        (void)lookfor(pnd, CurrVis, 0);
                        FreeNode(pnd);
                        pnd = NULLNODE;
                    }
                WriteParameterList(&pnd)?
                    {
                        ChkWriteln(pnd);
                        FreeNode(pnd);
                    }
                | %if (std_io_kind(pnd) == R_WRITESTR)
                    {
                        (void)lookfor(pnd, CurrVis, 0);
                        FreeNode(pnd);
                        pnd = NULLNODE;
                    }
                WriteParameterList(&pnd)
                    {
                        ChkWriteStr(pnd);
                        FreeNode(pnd);
                    }
                | %if (std_io_kind(pnd) == R_READSTR)
                    {
                        (void)lookfor(pnd, CurrVis, 0);
                        FreeNode(pnd);
                        pnd = NULLNODE;
                    }
                ActualParameterList(&pnd)
                    {
                        ChkReadStr(pnd);
                        FreeNode(pnd);
                    }
                | %if (std_io_kind(pnd) == R_STR)
                    {
                        (void)lookfor(pnd, CurrVis, 0);
                        FreeNode(pnd);
                        pnd = NULLNODE;
                    }
                WriteParameterList(&pnd)
                    {
                        ChkStrProc(pnd);
                        FreeNode(pnd);
                    }
                |
                    { pnd = MkNode(Call, pnd, NULLNODE, &dot); }
                [
                    ActualParameterList(&(pnd->nd_right))
                    [
                        /* Turbo/FPC pointer-typecast dereference or cast on LHS:
                         * e.g. pLongInt(@s[i-3])^ := ..., pByte($0)^ := 0
                         */
                        VariableAccessTail(&pnd)
                        BECOMES
                        Expression(&expp)
                            {
                                if (options['s'])
                                    error("assignment to call/cast expression is not standard Pascal");
                                AssignStat(pnd, expp);
                            }
                        |
                            {
                                ProcStat(pnd);

                                if (!err_occurred)
                                {
                                    CodeCall(pnd);
                                    if (pnd->nd_type)
                                    {
                                        arith rsz = IsConstructed(pnd->nd_type)
                                            ? pointer_size
                                            : (pnd->nd_type->tp_size < word_size
                                               ? word_size : pnd->nd_type->tp_size);
                                        C_asp(rsz);
                                    }
                                }

                                FreeNode(pnd);
                            }
                    ]
                    |
                        {
                            ProcStat(pnd);

                            if (!err_occurred)
                            {
                                CodeCall(pnd);
                                if (pnd->nd_type)
                                {
                                    arith rsz = IsConstructed(pnd->nd_type)
                                        ? pointer_size
                                        : (pnd->nd_type->tp_size < word_size
                                           ? word_size : pnd->nd_type->tp_size);
                                    C_asp(rsz);
                                }
                            }

                            FreeNode(pnd);
                        }
                ]
            ]
    ]
    /* end of changed part
     */
    ;

EmptyStatement
    :
    /* empty */
    ;

NonEmptyVarTail(struct node** pnd;)
    :
    '^'
        { *pnd = MkNode(Arrow, NULLNODE, *pnd, &dot); }
    VariableAccessTail(pnd)
    |
    '['
        { *pnd = MkNode(Arrsel, *pnd, NULLNODE, &dot); }
    Expression(&((*pnd)->nd_right))
    [
        UPTO
            {
                if (options['s'])
                    error("string slice is not standard Pascal");
                (*pnd)->nd_right = MkNode(Link, (*pnd)->nd_right, NULLNODE, &dot);
            }
        Expression(&((*pnd)->nd_right->nd_right))
        |
        [
            %persistent
            ','
                {
                    *pnd = MkNode(Arrsel, *pnd, NULLNODE, &dot);
                    (*pnd)->nd_symb = '[';
                }
            Expression(&((*pnd)->nd_right))
        ]*
    ]
    ']'
    VariableAccessTail(pnd)
    |
    '.'
        { *pnd = MkNode(Link, *pnd, NULLNODE, &dot); }
    IDENT
        { (*pnd)->nd_IDF = dot.TOK_IDF; }
    VariableAccessTail(pnd)
    ;

TryStatement
    {
        struct trystate tinfo;
    }
    :
    IDENT /* "try" */
        {
            try_depth++;
            CodeTryBegin(&tinfo);
        }
    StatementSequence
    [
        EXCEPT
            {
                try_depth--;
                CodeTryExcept(&tinfo);
            }
        ExceptPart
        |
        FINALLY
            {
                try_depth--;
                CodeTryFinally(&tinfo);
            }
        StatementSequence
    ]
    END
        { CodeTryEnd(&tinfo); }
    ;

ExceptPart
    :
    %if (is_on_start())
    OnClause
    [
        ';'
        OnClause?
    ]*
    [
        ELSE
        StatementSequence
    ]?
    |
    StatementSequence
    ;

OnClause
    {
        struct idf* eid = 0;
        struct scopelist* save_vis = CurrVis;
        int opened = 0;
        struct def* edf = 0;
    }
    :
    IDENT /* "on" */
    IDENT
        { eid = dot.TOK_IDF; }
    [
        ':'
        IDENT
            {
                /* Bind exception variable eid: Exception to _pexc_cur() */
                if (exception_type)
                {
                    open_scope();
                    opened = 1;
                    edf = define(eid, CurrentScope, D_VARIABLE);
                    if (edf)
                    {
                        edf->df_type = exception_type;
                        edf->df_flags |= (D_SET | D_USED | D_NOREG);
                        if (!err_occurred)
                        {
                            edf->var_off = TmpSpace(pointer_size, pointer_align);
                            C_cal("_pexc_cur");
                            C_lfr(pointer_size);
                            CodeAddrToTmp(edf->var_off);
                        }
                    }
                }
            }
        | /* on ExcType do ... without variable name */
    ]
    DO
    Statement
        {
            if (opened)
                close_scope(0);
            CurrVis = save_vis;
        }
    ;

/* ISO section 6.8.3.1, p. 128 */
StructuredStatement
    : CompoundStatement
    | ConditionalStatement
    | RepetitiveStatement
    | WithStatement
    ;

/* ISO section 6.8.2.4, p. 127 */
GotoStatement
    {
        struct node* nd;
    }
    : GOTO
    Label(&nd)
        { if (nd) TstLabel(nd, slevel); }
    ;

/* ISO section 6.8.3.3, p. 128 */
ConditionalStatement
    : %default
    CaseStatement
    | IfStatement
    ;

/* ISO section 6.8.3.6, p. 129 */
RepetitiveStatement
    : RepeatStatement
    | WhileStatement
    | ForStatement
    ;

/* ISO section 6.8.3.10, p. 132 */
WithStatement
    {
        struct scopelist* Save = CurrVis;
        struct node* nd;
    }
    : WITH
    RecordVariableList(&nd)
    DO Statement
        {
            EndWith(Save, nd);
            chk_labels(slevel + 1);
        }
    ;

RecordVariableList(struct node** pnd;)
    {
        struct node* nd;
    }
    : RecordVariable(&nd)
        {
            *pnd = nd = MkNode(Link, nd, NULLNODE, &dot);
            nd->nd_symb = ',';
        }
    [
        %persistent
        ','
            {
                nd->nd_right = MkLeaf(Link, &dot);
                nd = nd->nd_right;
            }
        RecordVariable(&(nd->nd_left))
    ]*
    ;

RecordVariable(struct node** pnd;)
    : VariableAccess(pnd)
        { WithStat(*pnd); }
    ;

/* ISO section 6.8.3.4, p. 128 */
IfStatement
    {
        struct node* nd;
        label l1 = ++text_label;
        label l2 = ++text_label;
    }
    : IF
    BooleanExpression(&nd)
        {
            struct desig ds;

            ds = InitDesig;
            if (!err_occurred)
                CodeExpr(nd, &ds, l1);
            FreeNode(nd);
        }
    THEN Statement
        { chk_labels(slevel + 1); }
    [
        %prefer
        /* closest matching */
        ELSE
            {
                C_bra(l2);
                C_df_ilb(l1);
            }
        Statement
            {
                C_df_ilb(l2);
                chk_labels(slevel + 1);
            }
        |
        /* empty */
            { C_df_ilb(l1); }
    ]
    ;

/* ISO section 6.8.3.5, p. 128 */
CaseStatement
    {
        struct node *casend, *nd;
        label exit_label;
        label default_label = NO_LABEL;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference states that a semicolon is optional before END,
     * and this is not LL(1).
     */
    CASE
        {
            casend = nd = MkLeaf(Link, &dot);
            casend->nd_lab = ++text_label;
            exit_label = ++text_label;
        }
    Expression(&(nd->nd_left))
        { CaseExpr(casend); }
    OF
    CaseListElement(&(nd->nd_right), exit_label)
        { nd = nd->nd_right; }
    CaseListElementTail(&(nd->nd_right), exit_label, &default_label)
    END
        { CaseEnd(casend, exit_label, default_label); }
    ;

CaseListElementTail(struct node** pnd; label exit_label; label* pdefault;)
    :
    /* This is a new rule, all because of a silly semicolon
     */
    /* empty */
    | %default
    ';'
    [
        /* empty */
        | ELSE
        CaseDefault(exit_label, pdefault)
        | %if (is_otherwise())
        IDENT
        CaseDefault(exit_label, pdefault)
        | CaseListElement(pnd, exit_label)
        CaseListElementTail(&((*pnd)->nd_right), exit_label, pdefault)
    ]
    | ELSE
    CaseDefault(exit_label, pdefault)
    ;

/* Turbo Pascal "else" and ISO 10206 "otherwise" part of a case
 * statement: a statement sequence that is executed when no case label
 * matches the selector.  Without it, an unmatched selector traps.
 */
CaseDefault(label exit_label; label* pdefault;)
    :
        {
            if (options['s'])
                error("case-statement: else/otherwise is not standard Pascal");
            *pdefault = ++text_label;
            C_df_ilb(*pdefault);
        }
    StatementSequence
        { C_bra(exit_label); }
    ;

CaseListElement(struct node** pnd; label exit_label;)
    : CaseLabelList(pnd)
    ':'
        {
            *pnd = MkNode(Link, *pnd, NULLNODE, &dot);
            (*pnd)->nd_lab = ++text_label;
            C_df_ilb(text_label);
        }
    Statement
        {
            C_bra(exit_label);
            chk_labels(slevel + 1);
        }
    ;

/* A list of case constants.  As an extension (Turbo Pascal, ISO 10206)
 * a case label may be a range lo..hi; nd_right of lo then holds hi.
 */
CaseLabelList(struct node** pnd;)
    {
        struct node* nd1;
    }
    : CaseLabel(&nd1)
        { *pnd = nd1; }
    [
        %persistent
        ','
        CaseLabel(&(nd1->nd_next))
            { nd1 = nd1->nd_next; }
    ]*
    ;

CaseLabel(struct node** pnd;)
    {
        struct node* hi;
    }
    : ConstSimpleExpr(pnd)
    [
        UPTO
        ConstSimpleExpr(&hi)
            {
                if (options['s'])
                    error("case-statement: case label range is not standard Pascal");
                if ((*pnd)->nd_class == Value && !(*pnd)->nd_right)
                    (*pnd)->nd_right = hi;
                else
                    FreeNode(hi);
            }
    ]?
    ;

/* ISO section 6.8.3.7, p. 129 */
RepeatStatement
    {
        struct node* nd;
        label repeatlb = ++text_label;
        struct loopstate save;
    }
    : REPEAT
        {
            C_df_ilb(repeatlb);
            EnterLoop(&save, NO_LABEL);
        }
    StatementSequence UNTIL
        {
            /* continue evaluates the condition */
            if (ContinueLabel)
                C_df_ilb(ContinueLabel);
        }
    BooleanExpression(&nd)
        {
            struct desig ds;

            ds = InitDesig;
            if (!err_occurred)
                CodeExpr(nd, &ds, repeatlb);
            FreeNode(nd);
            LeaveLoop(&save);
        }
    ;

/* ISO section 6.8.3.8, p. 129 */
WhileStatement
    {
        struct node* nd;
        label whilelb = ++text_label;
        label exitlb = ++text_label;
        struct loopstate save;
    }
    : WHILE
        { C_df_ilb(whilelb); }
    BooleanExpression(&nd)
        {
            struct desig ds;

            ds = InitDesig;
            if (!err_occurred)
                CodeExpr(nd, &ds, exitlb);
            FreeNode(nd);
            EnterLoop(&save, whilelb);
        }
    DO Statement
        {
            C_bra(whilelb);
            C_df_ilb(exitlb);
            LeaveLoop(&save);
            chk_labels(slevel + 1);
        }
    ;

/* ISO section 6.8.3.9, p. 130 */
ForStatement
    {
        register struct node* nd;
        struct node* cont = NULLNODE;
        int stepsize;
        label l1 = ++text_label;
        label l2 = ++text_label;
        arith tmp2 = (arith)0;
        struct loopstate save;
        struct forinstate fist;
    }
    : FOR
    /* ControlVariable must be an EntireVariable */
    IDENT
        { nd = MkLeaf(Name, &dot); }
    [
        BECOMES
        Expression(&(nd->nd_left))
        [
            TO
                { stepsize = 1; }
            | DOWNTO
                { stepsize = -1; }
        ]
        Expression(&(nd->nd_right))
            {
                ChkForStat(nd);
                if (!err_occurred)
                    tmp2 = CodeForStart(nd, stepsize, l1, l2);
                EnterLoop(&save, NO_LABEL);
            }
        DO Statement
            {
                /* continue goes to the next iteration test; break
                 * leaves after the exit code, which pops the copy of
                 * the control variable left on the stack at l2
                 */
                if (ContinueLabel)
                    C_df_ilb(ContinueLabel);
                if (!err_occurred)
                    CodeEndFor(nd, stepsize, l1, l2, tmp2);
                LeaveLoop(&save);
                EndForStat(nd);
                chk_labels(slevel + 1);
                if (tmp2)
                    FreeForTmp(nd, tmp2);
                FreeNode(nd);
            }
        | IN
        Expression(&cont)
            {
                if (options['s'])
                    error("for..in loop is not standard Pascal");
                fist.fi_ok = 0;
                if (ChkForInStat(nd, cont) && !err_occurred)
                    CodeBeginForIn(&fist, nd, cont);
                EnterLoop(&save, NO_LABEL);
            }
        DO Statement
            {
                if (ContinueLabel)
                    C_df_ilb(ContinueLabel);
                if (!err_occurred && fist.fi_ok)
                    CodeEndForIn(&fist);
                LeaveLoop(&save);
                EndForInStat(nd);
                chk_labels(slevel + 1);
                FreeNode(nd);
                FreeNode(cont);
            }
    ]
    ;

/* SPECIALSPECIALSPECIALSPECIALSPECIALSPECIALSPECIALSPECIALSPECIALSPECIAL */
/* ISO section 6.9, p. 132-136 */
ReadParameterList(struct node** pnd;)
    {
        register struct node* nd;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     */
    '('
    [
        /* Turbo Pascal / FPC empty readln() */
        {
            if (options['s'])
                error("empty parameter list is not standard Pascal");
            *pnd = NULLNODE;
        }
        | VariableAccess(pnd)
        /* possibly a FileVariable */
            {
                *pnd = nd = MkNode(Link, *pnd, NULLNODE, &dot);
                nd->nd_symb = ',';
            }
        [
            %persistent
            ','
                {
                    nd->nd_right = MkLeaf(Link, &dot);
                    nd = nd->nd_right;
                }
            VariableAccess(&(nd->nd_left))
        ]*
    ]
    ')'
    ;

WriteParameterList(struct node** pnd;)
    {
        register struct node* nd;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     */
    '('
    [
        /* Turbo Pascal / FPC empty writeln() */
        {
            if (options['s'])
                error("empty parameter list is not standard Pascal");
            *pnd = NULLNODE;
        }
        |
        /* Only the first WriteParameter can be a FileVariable !!
         */
        WriteParameter(pnd)
            {
                *pnd = nd = MkNode(Link, *pnd, NULLNODE, &dot);
                nd->nd_symb = ',';
            }
        [
            %persistent
            ','
                {
                    nd->nd_right = MkLeaf(Link, &dot);
                    nd = nd->nd_right;
                }
            WriteParameter(&(nd->nd_left))
        ]*
    ]
    ')'
    ;

WriteParameter(struct node** pnd;)
    {
        register struct node* nd;
    }
    : Expression(pnd)
        {
            if (!ChkExpression(*pnd))
                (*pnd)->nd_type = error_type;
            MarkUsed(*pnd);
            *pnd = nd = MkNode(Link, *pnd, NULLNODE, &dot);
            nd->nd_symb = ':';
        }
    [
        /* Here the first Expression can't be a FileVariable
         */
        ':'
            {
                nd->nd_right = MkLeaf(Link, &dot);
                nd = nd->nd_right;
            }
        Expression(&(nd->nd_left))
            {
                if (!ChkExpression(nd->nd_left))
                    nd->nd_left->nd_type = error_type;
                MarkUsed(nd->nd_left);
            }
        [
            ':'
                {
                    nd->nd_right = MkLeaf(Link, &dot);
                    nd = nd->nd_right;
                }
            Expression(&(nd->nd_left))
                {
                    if (!ChkExpression(nd->nd_left))
                        nd->nd_left->nd_type = error_type;
                    MarkUsed(nd->nd_left);
                }
        ]?
    ]?
    ;
