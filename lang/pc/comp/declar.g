/*
 * Reformat from the repository root (requires clang-format):
 *
 *     python3 util/LLgen/formatter.py -i lang/pc/comp/declar.g
 */

/* D E C L A R A T I O N S */

{
    #include "parameters.h"
    /* next line DEBUG */
    #include "debug.h"

    #include <stdlib.h>
    #include <stdio.h>
    #include <string.h>
    #include <stddef.h>
    #include <alloc.h>
    #include <assert.h>
    #include <em_arith.h>
    #include <em_label.h>
    #include <em_code.h>
    #include <pc_file.h>

    #include "LLlex.h"
    #include "chk_expr.h"
    #include "def.h"
    #include "idf.h"
    #include "main.h"
    #include "misc.h"
    #include "node.h"
    #include "scope.h"
    #include "type.h"
    #include "typequiv.h"
    #include "code.h"
    #include "error.h"
    #include "label.h"
    #include "enter.h"
    #include "lookup.h"
    #include "oop.h"
    #ifdef DBSYMTAB
        #include "stab.h"
    #endif


    int proclevel = 0; /* nesting level of procedures */
    int parlevel = 0; /* nesting level of parametersections */
    int expect_label = 0; /* so the parser knows that we expect a label */
    static int in_type_defs; /* in type definition part or not */
    static int LateDecls; /* in a declaration part after a routine */
    static struct idf* PendingResName = 0; /* ISO 10206 function f = res: T */

    /* Unit interfaces and method declarations precede Module's increment
     * of proclevel. A body that omits its parameters reuses this scope,
     * so give it the same level as a heading parsed with the body. */
    static void open_heading_scope(void)
    {
        open_scope();
        CurrentScope->sc_level = proclevel + 1;
    }

    static int is_builtin_unit_pfx(const char* name)
    {
        return IsUnitQualifier(name);
    }

    /* Turbo51 (turbo51.com/documentation) */
    static int is_memory_type(const char* name)
    {
        return strcmp(name, "data") == 0 || strcmp(name, "idata") == 0
            || strcmp(name, "xdata") == 0;
    }

    /* "Volatile;" / "BitAddressable;" after a variable declaration */
    static int var_directive_ahead(void)
    {
        return !options['s'] && dot.tk_symb == IDENT
            && (strcmp(dot.TOK_IDF->id_text, "volatile") == 0
                || strcmp(dot.TOK_IDF->id_text, "bitaddressable") == 0)
            && LLpeek() == ';';
    }

    static int PendingAssembler;

    static int is_t51_proc_directive(const char* name)
    {
        return strcmp(name, "interrupt") == 0 || strcmp(name, "using") == 0
            || strcmp(name, "usingany") == 0 || strcmp(name, "reentrant") == 0
            || strcmp(name, "assembler") == 0;
    }

    /* Interrupt <vector>: the procedure is named for mach/i51's vector
     * table (be.c isr_names: vector 3 + 8 * index) */
    static void t51_proc_directive(const char* name, struct node* nd)
    {
        static const char* isr[] = {
            "isr_int0", "isr_timer0", "isr_int1", "isr_timer1", "isr_uart",
            "isr_adc", "isr_lvd", "isr_pca", "isr_uart2", "isr_spi",
            "isr_int2", "isr_int3", "isr_timer2"
        };
        arith v;

        if (strcmp(name, "assembler") == 0)
        {
            /* the body is an asm block; a function leaves its result
             * at Result (.fra) */
            if (nd)
                error("nothing expected after assembler");
            PendingAssembler = 1;
            return;
        }
        if (!nd || nd->nd_class != Value || nd->nd_symb != INTEGER)
        {
            if (nd)
                error("integer expected after %s", name);
            return;
        }
        v = nd->nd_INT;
        if (strcmp(name, "interrupt") == 0)
        {
            if (v < 3 || (v - 3) % 8 || (v - 3) / 8 >= (arith)(sizeof(isr) / sizeof(isr[0])))
                error("interrupt vector %ld is not one of this target's", (long)v);
            else
                PendingProcName = (char*)isr[(v - 3) / 8];
        }
        else if (strcmp(name, "using") == 0 && (v < 0 || v > 3))
            error("register bank 0..3 expected after using");
    }

    static void EnterAbsVars(struct node* list, struct type* tp,
        arith addr, int map, int bit)
    {
        extern arith sfr_base;
        struct node* idp;

        if (map && sfr_base)
        {
            if (addr >= 0x80 && addr <= 0xFF)
                addr = t51_sfr_addr(addr);
            else if (addr < 0x80)
                error("absolute %ld: internal RAM is not addressable here (use an SFR $80..$FF, or XDATA)", (long)addr);
        }
        if (sfr_base && tp->tp_fund == T_FILE && addr >= 0
            && addr <= t51_sfr_addr(0xFF)
            && tp->tp_size > t51_sfr_addr(0x80) - addr)
            error("absolute file record overlaps the SFR window");
        if (bit > 7)
            error("bit number 0..7 expected");
        for (idp = list; idp; idp = idp->nd_next)
        {
            struct def* d = define(idp->nd_IDF, CurrentScope, D_VARIABLE);
            if (d)
            {
                d->df_type = tp;
                d->df_flags |= (D_SET | D_USED | D_NOREG | D_TCINIT);
                d->var_name = 0;
                d->var_abs = bit >= 0 ? VA_ABSBIT : VA_ABSBYTE;
                d->var_absaddr = addr;
                d->var_bit = bit >= 0 ? bit : 0;
            }
        }
        FreeNode(list);
    }

    /* Turbo51 "Var X: T absolute Forward" (in a unit): the program binds
     * it; until then it is read and written through t51f_<name>_get and
     * _put (desig.c, lookup.c) */
    static void EnterFwdVars(struct node* list, struct type* tp)
    {
        struct node* idp;

        if (!(tp->tp_fund & T_ORDINAL) || tp->tp_size != word_size)
            error("absolute Forward: an ordinal type of one word expected (Boolean, Byte, Char, Word, Integer)");
        for (idp = list; idp; idp = idp->nd_next)
        {
            struct def* d = define(idp->nd_IDF, CurrentScope, D_VARIABLE);
            if (d)
            {
                d->df_type = tp;
                d->df_flags |= (D_SET | D_USED | D_NOREG | D_TCINIT);
                d->var_name = 0;
                d->var_abs = VA_FWD;
                d->var_absaddr = 0;
                d->var_bit = 0;
            }
        }
        FreeNode(list);
    }

    /* "Unit.Var: T absolute P3.4" in the program: where a unit's absolute
     * Forward variable lives */
    static int t51_qualified_ahead(void)
    {
        extern arith sfr_base;

        return sfr_base && !options['s'] && dot.tk_symb == IDENT
            && IsUnitQualifier(dot.TOK_IDF->id_text) && LLpeek() == '.';
    }

    static void BindForward(struct idf* unit, struct idf* id, struct type* tp,
        struct idf* abs_id, int bit, struct node* abs_nd)
    {
        extern arith sfr_base;
        struct def* df = t51_lookup(id->id_text);
        arith addr = 0;

        if (!df || df->df_kind != D_VARIABLE || df->var_abs != VA_FWD)
        {
            error("\"%s.%s\": a variable declared absolute Forward expected",
                unit->id_text, id->id_text);
            return;
        }
        if (tp != error_type && !TstTypeEquiv(tp, df->df_type))
            error("\"%s.%s\": not the type it was declared with", unit->id_text, id->id_text);
        if (abs_id)
        {
            struct def* cdf = t51_lookup(abs_id->id_text);

            if (cdf && cdf->df_kind == D_CONST && cdf->con_const
                && cdf->con_const->nd_symb == INTEGER)
                abs_nd = cdf->con_const;
            else if (cdf && cdf->df_kind == D_VARIABLE
                && (cdf->var_abs == VA_ABSBYTE || cdf->var_abs == VA_ABSBIT))
            {
                if (bit >= 0 && cdf->var_abs != VA_ABSBYTE)
                    error("\"%s\": bit of a byte expected", abs_id->id_text);
                else if (bit < 0 && cdf->var_abs == VA_ABSBIT)
                    bit = cdf->var_bit;
                if (bit > 7)
                    error("bit number 0..7 expected");
                T51BindForward(df, cdf->var_absaddr, bit);
                return;
            }
            else
            {
                error("\"%s\": an SFR, a bit or an address expected after absolute",
                    abs_id->id_text);
                return;
            }
        }
        if (!abs_nd || abs_nd->nd_class != Value || abs_nd->nd_symb != INTEGER)
        {
            error("integer address expected after absolute");
            return;
        }
        addr = abs_nd->nd_INT;
        if (addr >= 0x80 && addr <= 0xFF)
            addr = t51_sfr_addr(addr);
        else if (addr < 0x80)
            error("absolute %ld: internal RAM is not addressable here (use an SFR $80..$FF, or XDATA)", (long)addr);
        if (bit > 7)
            error("bit number 0..7 expected");
        T51BindForward(df, addr, bit);
    }

    static int is_routine_modifier(const char* name)
    {
        return strcmp(name, "inline") == 0
            || strcmp(name, "overload") == 0
            || strcmp(name, "cdecl") == 0
            || strcmp(name, "stdcall") == 0
            || strcmp(name, "register") == 0
            || strcmp(name, "pascal") == 0
            || strcmp(name, "safecall") == 0;
    }

    /* ISO 6.2.2-12 (DEV043): record applied type/pointer identifiers inside a
     * record's field list so a field of the same name in that record scope is
     * diagnosed under strict ISO mode (-s).
     */
    struct rec_ref {
        struct idf* id;
        struct rec_ref* next;
    };
    struct rec_ctx {
        struct rec_ref* refs;
        struct rec_ctx* prev;
    };
    static struct rec_ctx* cur_rec_ctx;

    static void rec_note_ref(struct idf* id)
    {
        if (options['s'] && cur_rec_ctx && id)
        {
            struct rec_ref* r = (struct rec_ref*)malloc(sizeof(*r));
            r->id = id;
            r->next = cur_rec_ctx->refs;
            cur_rec_ctx->refs = r;
        }
    }

    /* ISO 6.2.2 / 6.6.3.1: type identifiers used in a formal parameter list
     * prevent parameter-name clashes in the same heading (DEV044), but do not
     * enter the procedure/function block's own defining region (CONF104).
     */
    static void clear_heading_inuse(void)
    {
        struct def** pp = &CurrentScope->sc_def;

        while (*pp)
        {
            struct def* df = *pp;
            if (df->df_kind == D_INUSE)
            {
                *pp = df->df_nextinscope;
                remove_def(df);
            }
            else
                pp = &df->df_nextinscope;
        }
    }
}

/* Turbo Pascal / FPC unit interface declarations.
 * When importing == 0 (compiling the unit itself), routines are entered as
 * forward declarations with exported names and variables are marked D_EXPORTED.
 * When importing == 1 (imported via uses), routines are entered as D_EXTERN
 * and variables are marked D_TCINIT (external BSS owned by the unit object).
 */
UnitInterfaceDecls(int importing;)
    {
        struct node* nd;
        struct type* tp;
        struct scopelist* scl;
        struct def* mark;
        struct def* d;
    }
    :
    [
        CONST
        [
            %persistent
            ConstantDefinition ';'
        ]+
    |
        TYPE
            {
                in_type_defs = 1;
                OopImporting = importing;
            }
        [
            %persistent
            TypeDefinition ';'
        ]+
            {
                in_type_defs = 0;
                OopImporting = 0;
                chk_forw_types();
            }
    |
        VAR
            { mark = CurrentScope->sc_def; }
        [
            %persistent
            VariableDeclaration ';'
        ]+
            {
                for (d = CurrentScope->sc_def; d && d != mark; d = d->df_nextinscope)
                {
                    if (d->df_kind == D_VARIABLE)
                    {
                        if (importing)
                        {
                            d->df_flags |= (D_SET | D_USED | D_NOREG | D_TCINIT);
                            if (d->var_name && !err_occurred)
                                C_exa_dnam(d->var_name);
                        }
                        else
                            d->df_flags |= (D_USED | D_NOREG | D_EXPORTED);
                    }
                }
            }
    |
        LabelDeclarationSection
    |
        { open_heading_scope(); }
        ProcedureHeading(&nd, &tp)
        ';'
            {
                scl = CurrVis;
                close_scope(0);
            }
        [
            %while (!options['s'] && dot.tk_symb == IDENT && is_routine_modifier(dot.TOK_IDF->id_text))
            IDENT ';'
        ]*
            {
                DoDirective(str2idf(importing ? "extern" : "forward", 0), nd, tp, scl, 0);
            }
    |
        { open_heading_scope(); }
        FunctionHeading(&nd, &tp)
        ';'
            {
                scl = CurrVis;
                close_scope(0);
            }
        [
            %while (!options['s'] && dot.tk_symb == IDENT && is_routine_modifier(dot.TOK_IDF->id_text))
            IDENT ';'
        ]*
            {
                PendingResName = 0;
                if (!tp)
                    node_error(nd, "function \"%s\": illegal declaration", nd->nd_IDF->id_text);
                else
                    DoDirective(str2idf(importing ? "extern" : "forward", 0), nd, tp, scl, 1);
            }
    ]*
    ;

/* ISO section 6.2.1, p. 93 */
Block(struct def* df;)
    {
        arith i;
    }
    :
        { text_label = (label)0; }
    Module(df, &i)
    CompoundStatement
        {
            if (!err_occurred)
                CodeEndBlock(df, i);
            if (df)
                EndBlock(df);
            FreeNode(BlockScope->sc_lablist);
        }
    ;

LabelDeclarationSection
    {
        struct node* nd;
    }
    :
        LABEL
        Label(&nd)
            {
                if (nd)
                {
                    DeclLabel(nd);
                    if (nd->nd_def)
                    {
                        nd->nd_next = CurrentScope->sc_lablist;
                        CurrentScope->sc_lablist = nd;
                    }
                    else
                        FreeNode(nd);
                }
            }
        [
            %persistent
            ','
            Label(&nd)
                {
                    if (nd)
                    {
                        DeclLabel(nd);
                        if (nd->nd_def)
                        {
                            nd->nd_next = CurrentScope->sc_lablist;
                            CurrentScope->sc_lablist = nd;
                        }
                        else
                            FreeNode(nd);
                    }
                }
        ]*
        ';'
    ;

Module(struct def* df; arith* i;)
    {
        label save_label;
        int decl_stage = 0;
    }
    :
    /* ISO 7185 requires label, const, type, var in order and at most once each;
     * Turbo Pascal / FreePascal / Extended Pascal allows repeated or
     * reordered declaration parts.
     */
    [
        CONST
            {
                if (options['s'] && decl_stage >= 2)
                    error("out-of-order or repeated const part is not standard Pascal");
                if (decl_stage < 2)
                    decl_stage = 2;
            }
        [
            %persistent
            ConstantDefinition ';'
        ]+
    |
        TYPE
            {
                if (options['s'] && decl_stage >= 3)
                    error("out-of-order or repeated type part is not standard Pascal");
                if (decl_stage < 3)
                    decl_stage = 3;
                in_type_defs = 1;
            }
        [
            %persistent
            TypeDefinition ';'
        ]+
            {
                in_type_defs = 0;
                /* resolve forward references */
                chk_forw_types();
            }
    |
        VAR
            {
                if (options['s'] && decl_stage >= 4)
                    error("out-of-order or repeated var part is not standard Pascal");
                if (decl_stage < 4)
                    decl_stage = 4;
            }
        [
            %persistent
            VariableDeclaration ';'
        ]+
    |
        {
            if (options['s'] && decl_stage >= 1)
                error("out-of-order or repeated label part is not standard Pascal");
            if (decl_stage < 1)
                decl_stage = 1;
        }
        LabelDeclarationSection
    ]*
        {
            /* Turbo Pascal (FPC, Delphi): "result" names the result of the
             * function whose body this is; it is an ordinary variable at the
             * result's stack offset.  It is created after the declarations,
             * so that a program may declare a result of its own.
             */
            if (!options['s'] && CurrentFuncDef != 0 && CurrentResultDef == 0
                && CurrentFuncDef->prc_res != 0
                && lookup(str2idf("result", 0), CurrentScope, D_INUSE) == 0)
            {
                struct def* rdf = define(str2idf("result", 0), CurrentScope,
                                         D_VARIABLE);

                if (rdf)
                {
                    rdf->df_type = ResultType(CurrentFuncDef->df_type);
                    rdf->var_off = CurrentFuncDef->prc_res;
                    rdf->var_result = CurrentFuncDef;
                    rdf->df_flags |= D_RESULT | D_USED;
                    CurrentResultDef = rdf;
                }
            }
            /* ISO 10206 explicit result variable name: function f(...) = g: T; */
            if (!options['s'] && CurrentFuncDef != 0 && CurrentFuncDef->prc_res != 0
                && CurrentFuncDef->prc_resname != 0
                && lookup(CurrentFuncDef->prc_resname, CurrentScope, D_INUSE) == 0)
            {
                struct def* rdf = define(CurrentFuncDef->prc_resname, CurrentScope,
                                         D_VARIABLE);
                if (rdf)
                {
                    rdf->df_type = ResultType(CurrentFuncDef->df_type);
                    rdf->var_off = CurrentFuncDef->prc_res;
                    rdf->var_result = CurrentFuncDef;
                    rdf->df_flags |= D_RESULT | D_USED;
                    if (!CurrentResultDef)
                        CurrentResultDef = rdf;
                }
            }
            if (!proclevel)
            {
                chk_prog_params();
                BssVar();
            }
            proclevel++;
            save_label = text_label;
        }
    ProcedureAndFunctionDeclarationPart
        {
            text_label = save_label;
            {
                /* a label section after the routines (FPC) numbered its
                 * labels from their counter: keep clear of them */
                struct def* ld;

                for (ld = CurrentScope->sc_def; ld; ld = ld->df_nextinscope)
                    if (ld->df_kind == D_LABEL && ld->lab_no > text_label)
                        text_label = ld->lab_no;
            }

            proclevel--;
            chk_directives();

            /* needed with labeldefinitions
               and for-statement
            */
            BlockScope = CurrentScope;

            if (!err_occurred)
                *i = CodeBeginBlock(df);
        }
    ;

ProcedureAndFunctionDeclarationPart
    : [
        [
            ProcedureDeclaration
            | FunctionDeclaration
        ]
        ';'
        /* Turbo Pascal also allows a const, type or var part between the
         * routines and after them; ISO 7185 allows none of these.
         */
        LateDeclarationPart
    ]*
    ;

/* A declaration part that follows a procedure or function declaration.
 * "proclevel" is 1 in the program's own block, so a variable part there
 * holds global variables (whose bss has already been written, and must be
 * written for the new ones); it is greater inside a routine, where they are
 * locals like any other.
 */
LateDeclarationPart
    {
        struct def* mark;
    }
    :
    [
        {
            mark = GlobalScope->sc_def;
            LateDecls = 1;
            if (options['s'])
                error("declaration part after a routine is not standard Pascal");
        }
        VAR
        [
            %persistent
            VariableDeclaration ';'
        ]+
            {
                LateDecls = 0;
                if (!err_occurred && proclevel == 1)
                    BssVarUntil(mark);
            }
    |
        {
            if (options['s'])
                error("declaration part after a routine is not standard Pascal");
        }
        CONST
        [
            %persistent
            ConstantDefinition ';'
        ]+
    |
        {
            if (options['s'])
                error("declaration part after a routine is not standard Pascal");
            in_type_defs = 1;
        }
        TYPE
        [
            %persistent
            TypeDefinition ';'
        ]+
            {
                in_type_defs = 0;
                chk_forw_types();
            }
    |
        {
            if (options['s'])
                error("declaration part after a routine is not standard Pascal");
        }
        LabelDeclarationSection
    ]
        LateDeclarationPart
    |
        /* empty */
    ;

/* ISO section 6.1.6, p. 92 */
IntLabel(struct node** pnd;)
    {
        char lab[5];
    }
    :
        { expect_label = 1; }
    INTEGER
    /* not really an integer, in [0..9999] */
        {
            if (dot.TOK_INT < 0 || dot.TOK_INT > 9999)
            {
                if (dot.TOK_INT != -1) /* This means insertion */
                    error("label must lie in closed interval [0..9999]");
                *pnd = NULLNODE;
            }
            else
            {
                sprintf(lab, "%d", (int)dot.TOK_INT);
                *pnd = MkLeaf(Name, &dot);
                (*pnd)->nd_IDF = str2idf(lab, 1);
            }
            expect_label = 0;
        }
    ;

/* Label in LABEL declarations and GOTO statements: ISO 7185 integer label,
 * or Turbo/FPC identifier label when -s is not set.
 */
Label(struct node** pnd;)
    :
    IntLabel(pnd)
    |
    IDENT
        {
            if (options['s'])
            {
                error("identifier label is not standard Pascal");
                *pnd = NULLNODE;
            }
            else
                *pnd = MkLeaf(Name, &dot);
        }
    ;


/* Turbo/FPC typed constant initializer: recursive parenthesized list for
 * fixed arrays and records, or a scalar/string constant expression.
 */
TypedConstInit(struct type* tp; struct node** pnd;)
    {
        struct node *head = NULLNODE, *tail = NULLNODE, *el;
        struct idf *fid;
        struct def *fdf;
    }
    :
    %if (!options['s'] && tp && tp->tp_fund == T_ARRAY
         && !IsTurboString(tp))
    '('
    [
        TypedConstInit(tp->arr_elem, &el)
            {
                head = tail = MkNode(Link, el, NULLNODE, &dot);
                head->nd_symb = ',';
            }
        [
            ','
            TypedConstInit(tp->arr_elem, &el)
                {
                    tail->nd_right = MkNode(Link, el, NULLNODE, &dot);
                    tail = tail->nd_right;
                    tail->nd_symb = ',';
                }
        ]*
        |
        /* empty dynamic array initializer () */
            {
                if (!IsDynArray(tp))
                    error("empty fixed array initializer");
            }
    ]
    ')'
        {
            if (IsDynArray(tp))
            {
                dot.tk_symb = SET;
                *pnd = MkNode(Xset, NULLNODE, head, &dot);
                (*pnd)->nd_type = tp;
            }
            else
                *pnd = head;
        }
    |
    %if (!options['s'] && tp && tp->tp_fund == T_RECORD)
    '('
    [
        IDENT
            {
                fid = dot.TOK_IDF;
                fdf = lookup(fid, tp->rec_scope, D_INUSE);
                if (!fdf || fdf->df_kind != D_FIELD)
                {
                    error("\"%s\": unknown record field", fid->id_text);
                    fdf = 0;
                }
            }
        ':'
        TypedConstInit(fdf ? fdf->df_type : error_type, &el)
            {
                head = tail = MkNode(Link, el, NULLNODE, &dot);
                head->nd_symb = ':';
                head->nd_IDF = fid;
            }
        [
            ';'
            [
                IDENT
                    {
                        fid = dot.TOK_IDF;
                        fdf = lookup(fid, tp->rec_scope, D_INUSE);
                        if (!fdf || fdf->df_kind != D_FIELD)
                        {
                            error("\"%s\": unknown record field", fid->id_text);
                            fdf = 0;
                        }
                    }
                ':'
                TypedConstInit(fdf ? fdf->df_type : error_type, &el)
                    {
                        tail->nd_right = MkNode(Link, el, NULLNODE, &dot);
                        tail = tail->nd_right;
                        tail->nd_symb = ':';
                        tail->nd_IDF = fid;
                    }
                | /* optional trailing semicolon before ')' */
            ]
        ]*
    ]?
    ')'
        {
            if (!head)
            {
                head = MkLeaf(Link, &dot);
                head->nd_symb = ':';
                head->nd_IDF = (struct idf *)0;
            }
            *pnd = head;
        }
    |
    ConstExpr(pnd)
    ;

/* ISO section 6.3, p. 95 */
ConstantDefinition
    {
        register struct idf* id;
        register struct def* df;
        struct node* nd;
        struct type* tp = NULLTYPE;
    }
    : IDENT
        { id = dot.TOK_IDF; }
    [
        '='
        ConstExpr(&nd)
            {
                if ((df = define(id, CurrentScope, D_CONST)))
                {
                    df->con_const = nd;
                    df->df_type = nd->nd_type;
                    df->df_flags |= D_SET;
    #ifdef DBSYMTAB
                    if (options['g'])
                        stb_string(df, D_CONST);
    #endif /* DBSYMTAB */
                }
            }
        |
        /* Turbo Pascal typed constant (scalar, string, array, or record) */
        ':'
        TypeDenoter(&tp)
        '='
        TypedConstInit(tp, &nd)
            {
                if (options['s'])
                    error("typed constant is not standard Pascal");
                if (tp != error_type && IsDynArray(tp) && nd->nd_class == Xset)
                {
                    /* Typed constant dynamic array: const a: array of T = (e1, e2, ...) */
                    if ((df = define(id, CurrentScope, D_VARIABLE)))
                    {
                        df->df_type = tp;
                        if (proclevel > 1 || (proclevel == 1 && !LateDecls))
                        {
                            CurrVis->sc_scope->sc_off -= tp->tp_size;
                            df->var_off = CurrVis->sc_scope->sc_off;
                        }
                        else
                        {
                            static int tcda_seq = 0;
                            char nbuf[32];
                            sprintf(nbuf, "_tcd%d", ++tcda_seq);
                            df->var_name = strdup(nbuf);
                            df->df_flags |= D_NOREG;
                        }
                        df->var_init = nd;
                        df->df_flags |= (D_SET | D_USED);
                    }
                    else
                        FreeNode(nd);
                }
                else if (tp != error_type && (((tp->tp_fund == T_ARRAY
                    && !IsTurboString(tp) && !IsDynArray(tp))
                    || tp->tp_fund == T_RECORD)
                    && (nd->nd_class == Link
                        || (IsCharArray(tp) && nd->nd_class == Value
                            && (nd->nd_type->tp_fund == T_STRINGCONST
                                || nd->nd_type == char_type)))))
                {
                    if ((df = define(id, CurrentScope, D_VARIABLE)))
                    {
                        static int tc_seq = 0;
                        char nbuf[32];
                        sprintf(nbuf, "_tc%d", ++tc_seq);
                        df->df_type = tp;
                        df->var_name = strdup(nbuf);
                        df->df_flags |= (D_SET | D_USED | D_NOREG | D_TCINIT);
                        CodeTypedConstData(df, nd);
                    }
                    FreeNode(nd);
                }
                else
                {
                    if (tp != error_type && nd->nd_type != error_type
                        && !TstAssCompat(tp, nd->nd_type))
                        node_error(nd, "type incompatibility in typed constant");
                    if ((df = define(id, CurrentScope, D_CONST)))
                    {
                        df->con_const = nd;
                        df->df_type = (tp != error_type && nd->nd_type != error_type
                                       && (tp->tp_fund & T_ORDINAL)
                                       && TstAssCompat(tp, nd->nd_type))
                                      ? tp
                                      : nd->nd_type;
                        df->df_flags |= D_SET;
    #ifdef DBSYMTAB
                        if (options['g'])
                            stb_string(df, D_CONST);
    #endif /* DBSYMTAB */
                    }
                }
            }
    ]
    ;

/* ISO section 6.4.1, p. 96 */
TypeDefinition
    {
        register struct idf* id;
        register struct def* df;
        struct type* tp;
    }
    : IDENT
        { id = dot.TOK_IDF; }
    '='
        { TypeDefIdf = id; }
    TypeDenoter(&tp)
    [
        /* Turbo51: PByteX = ^Byte XDATA (ACK has one data space) */
        %while (!options['s'] && dot.tk_symb == IDENT && is_memory_type(dot.TOK_IDF->id_text))
        IDENT
    ]*
        {
            TypeDefIdf = 0;
            if (OopDefined == id)
                /* an object or class type: already defined (oop.c) */
                OopDefined = 0;
            else if ((df = define(id, CurrentScope, D_TYPE)))
            {
                df->df_type = tp;
                df->df_flags |= D_SET;
    #ifdef DBSYMTAB
                if (options['g'])
                    stb_string(df, D_TYPE);
    #endif /* DBSYMTAB */
            }
        }
    ;

TypeDenoter(struct type** ptp;)
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     */
    %if (oop_is_type_start())
    ObjectType(ptp)
    | TypeIdentifierOrSubrangeType(ptp)
    | PointerType(ptp)
    | StructuredType(ptp)
    | EnumeratedType(ptp)
    | ProceduralType(ptp)
    ;

/* Turbo Pascal / FPC procedural and functional types:
 *   procedure[(params)]
 *   function[(params)]: ResultType
 */
ProceduralType(struct type** ptp;)
    {
        struct node* fpl = NULLNODE;
        struct type* rtp = NULLTYPE;
        struct paramlist* pr = 0;
        arith nb_pars = 0;
    }
    :
    [
        PROCEDURE
            {
                if (options['s'])
                    error("procedural type is not standard Pascal");
                open_scope();
                parlevel++;
            }
        [
            FormalParameterList(&fpl)
                {
                    if (fpl)
                        nb_pars = EnterParTypes(fpl, &pr);
                }
        ]?
            {
                parlevel--;
                close_scope(0);
                *ptp = proc_type(pr, nb_pars);
                if (fpl)
                    FreeNode(fpl);
            }
    |
        FUNCTION
            {
                if (options['s'])
                    error("procedural type is not standard Pascal");
                open_scope();
                parlevel++;
            }
        [
            FormalParameterList(&fpl)
                {
                    if (fpl)
                        nb_pars = EnterParTypes(fpl, &pr);
                }
        ]?
        ':'
        HeadingTypeIdentifier(&rtp)
            {
                parlevel--;
                close_scope(0);
                if (IsConstructed(rtp) && (options['s'] || rtp->tp_fund == T_FILE || (rtp->tp_flags & T_HASFILE)))
                {
                    error("function type has an illegal result type");
                    rtp = error_type;
                }
                *ptp = func_type(pr, nb_pars, rtp);
                if (fpl)
                    FreeNode(fpl);
            }
    ]
    ;

TypeIdentifierOrSubrangeType(struct type** ptp;)
    {
        struct node *nd1, *nd2;
    }
    :
    /* This is a new rule because the grammar specified by the standard
     * is not exactly LL(1) (see TypeDenoter).
     */
    [
        %prefer
        IDENT
            { nd1 = MkLeaf(Name, &dot); }
        [
            /* Built-in unit qualified type: Types.TIntegerDynArray, System.Integer */
            '.' IDENT
                {
                    if (options['s'] || !is_builtin_unit_pfx(nd1->nd_IDF->id_text))
                        error("\"%s\": unknown unit prefix in type", nd1->nd_IDF->id_text);
                    nd1->nd_IDF = dot.TOK_IDF;
                    rec_note_ref(nd1->nd_IDF);
                    chk_type_id(ptp, nd1);
                    FreeNode(nd1);
                }
            |
            /* Delphi generic dynamic array shorthand: TArray<ElemType> */
            '<'
            TypeDenoter(ptp)
            '>'
                {
                    if (options['s'] || strcmp(nd1->nd_IDF->id_text, "tarray") != 0)
                        error("generic type syntax is not standard Pascal");
                    *ptp = (*ptp != error_type) ? dyn_array_type(*ptp) : error_type;
                    FreeNode(nd1);
                }
            |
            /* Turbo Pascal string[cap] and ISO 10206 string(cap): the
             * identifier must be the predefined "string" type, and the
             * capacity is a constant integer expression.
             */
            [
                '[' Expression(&nd2) ']'
                | '(' Expression(&nd2) ')'
            ]
                {
                    struct idf* id = nd1->nd_IDF;

                    *ptp = error_type;
                    if (ChkLinkOrName(nd1) && nd1->nd_class == Def
                        && nd1->nd_def->df_type == turbo_string255_type)
                    {
                        if (!ChkExpression(nd2) || nd2->nd_class != Value
                            || BaseType(nd2->nd_type) != int_type)
                            node_error(nd2, "string length must be an integer constant");
                        else
                            *ptp = turbo_string_type(nd2->nd_INT);
                    }
                    else
                        node_error(nd1, "\"%s\": not a string type",
                                   id ? id->id_text : "?");
                    FreeNode(nd1);
                    FreeNode(nd2);
                }
            |
            /* empty */
            /* at this point IDENT must be a TypeIdentifier !! */
                {
                    rec_note_ref(nd1->nd_IDF);
                    chk_type_id(ptp, nd1);
                    FreeNode(nd1);
                }
            |
            /* at this point IDENT must be a Constant !! */
                { (void)ChkConstant(nd1); }
            UPTO
            ConstSimpleExpr(&nd2)
                {
                    *ptp = subr_type(nd1, nd2);
                    FreeNode(nd1);
                    FreeNode(nd2);
                }
        ]
        | Constant(&nd1)
        UPTO
        ConstSimpleExpr(&nd2)
            {
                *ptp = subr_type(nd1, nd2);
                FreeNode(nd1);
                FreeNode(nd2);
            }
    ]
    ;

TypeIdentifier(struct type** ptp;)
    {
        register struct node* nd;
    }
    : IDENT
        { nd = MkLeaf(Name, &dot); }
    [
        '.' IDENT
            {
                if (options['s'] || !is_builtin_unit_pfx(nd->nd_IDF->id_text))
                    error("\"%s\": unknown unit prefix in type", nd->nd_IDF->id_text);
                nd->nd_IDF = dot.TOK_IDF;
            }
        | /* empty */
    ]
        {
            chk_type_id(ptp, nd);
            FreeNode(nd);
        }
    ;

/* ISO 6.2.2 / 6.6.3.1: type identifiers in a procedure/function heading
 * (formal parameter types, conformant array index/component types, and
 * function result type) are resolved in the enclosing scope, outside the
 * procedure/function's own parameter and block scope.
 */
HeadingTypeIdentifier(struct type** ptp;)
    {
        struct scopelist* save_vis = CurrVis;
    }
    :
        {
            if (nextvisible(CurrVis))
                CurrVis = nextvisible(CurrVis);
        }
    TypeIdentifier(ptp)
        { CurrVis = save_vis; }
    ;

/* ISO section 6.5.1, p. 105 */
VariableDeclaration
    {
        struct node* VarList;
        struct type* tp;
        struct node* init = NULLNODE;
        struct idf* abs_id = 0;
        struct node* abs_nd = 0;
        int abs_bit = -1;
        int abs_xdata = 0;
        struct idf* abs_unit = 0;
        struct idf* abs_qid = 0;
        struct def* mark;
    }
    :
    /* Turbo51: "Volatile;" after a declaration (ACK does not keep
     * variables in registers across statements: nothing to do) */
    %if (var_directive_ahead())
    IDENT
    |
    /* Turbo51: Unit.Var: T absolute P3.4 binds a unit's absolute Forward */
    %if (t51_qualified_ahead())
    IDENT
        { abs_unit = dot.TOK_IDF; }
    '.' IDENT
        { abs_qid = dot.TOK_IDF; }
    ':'
    TypeDenoter(&tp)
    IDENT
        {
            if (strcmp(dot.TOK_IDF->id_text, "absolute") != 0)
                error("absolute expected");
        }
    [
        %if (dot.tk_symb == IDENT)
        IDENT
            { abs_id = dot.TOK_IDF; }
        [
            '.' INTEGER
                { abs_bit = (int) dot.TOK_INT; }
        ]?
    |
        ConstExpr(&abs_nd)
    ]
        { BindForward(abs_unit, abs_qid, tp, abs_id, abs_bit, abs_nd); }
    |
    IdentifierList(&VarList)
    ':'
    TypeDenoter(&tp)
    [
        /* Turbo51 memory type: DATA, IDATA, XDATA (ACK keeps all of
         * them in its one data space; it matters to "absolute") */
        %while (!options['s'] && dot.tk_symb == IDENT && is_memory_type(dot.TOK_IDF->id_text))
        IDENT
            { abs_xdata = strcmp(dot.TOK_IDF->id_text, "xdata") == 0; }
    ]*
    [
        %if (!options['s'] && dot.tk_symb == IDENT && strcmp(dot.TOK_IDF->id_text, "absolute") == 0)
        IDENT
        [
            %if (dot.tk_symb == IDENT)
            IDENT
                { abs_id = dot.TOK_IDF; }
            [
                /* Turbo51: Boolean absolute P1.7 (a bit of a byte) */
                '.' INTEGER
                    { abs_bit = (int) dot.TOK_INT; }
            ]?
        |
            ConstExpr(&abs_nd)
        ]
        |
        [
            '='
            |
            /* ISO 10206 Extended Pascal variable initializer: var x: T value expr; */
            IDENT
                {
                    if (options['s'] || strcmp(dot.TOK_IDF->id_text, "value") != 0)
                        error("';' or '=' expected after variable type");
                }
        ]
        TypedConstInit(tp, &init)
            {
                if (options['s'])
                    error("initialized variable is not standard Pascal");
                if (init->nd_class != Link && init->nd_class != Xset
                    && tp != error_type && init->nd_type != error_type
                    && !TstAssCompat(tp, init->nd_type))
                    node_error(init, "type incompatibility in variable initializer");
            }
    ]?
        {
            if (abs_id && !abs_nd && !strcmp(abs_id->id_text, "forward"))
            {
                extern arith sfr_base;

                if (!sfr_base || abs_bit >= 0)
                    error("absolute Forward is for the 8051 targets' units");
                else
                    EnterFwdVars(VarList, tp);
                VarList = 0;
                abs_id = 0;
            }
            if (abs_id && !abs_nd)
            {
                /* absolute <constant identifier> is an address too */
                struct node* cn = MkLeaf(Name, &dot);
                struct def* cdf;

                cn->nd_IDF = abs_id;
                cdf = lookfor(cn, CurrVis, 0);
                if (cdf && cdf->df_kind == D_CONST && cdf->con_const
                    && cdf->con_const->nd_symb == INTEGER)
                {
                    abs_nd = cdf->con_const;
                    abs_id = 0;
                }
                else if (cdf && cdf->df_kind == D_VARIABLE && cdf->var_abs)
                {
                    /* absolute <SFR or absolute variable>[.bit] */
                    if (abs_bit >= 0 && cdf->var_abs != VA_ABSBYTE)
                        error("\"%s\": bit of a byte expected", abs_id->id_text);
                    EnterAbsVars(VarList, tp, cdf->var_absaddr, 0,
                        abs_bit >= 0 ? abs_bit : cdf->var_abs == VA_ABSBIT ? cdf->var_bit : -1);
                    abs_id = 0;
                    VarList = 0;
                }
                else if (abs_bit >= 0)
                {
                    error("\"%s\": bit of an absolute byte expected", abs_id->id_text);
                    abs_bit = -1;
                }
                FreeNode(cn);
            }
            if (abs_nd)
            {
                /* Turbo51 / TP: var a: T absolute <address> */
                if (abs_nd->nd_class != Value || abs_nd->nd_symb != INTEGER)
                    error("integer address expected after absolute");
                else
                    EnterAbsVars(VarList, tp, abs_nd->nd_INT, !abs_xdata, abs_bit);
                VarList = 0;
            }
            else if (!abs_id && !VarList)
                ;
            else if (abs_id)
            {
                /* Turbo/FPC variable aliasing: var a: T absolute b; */
                struct scopelist* sc = CurrVis;
                struct def* tdf = 0;
                struct node* idp;
                while (sc)
                {
                    if ((tdf = lookup(abs_id, sc->sc_scope, D_INUSE)))
                        break;
                    sc = nextvisible(sc);
                }
                if (!tdf || tdf->df_kind != D_VARIABLE)
                {
                    error("\"%s\": variable expected after absolute", abs_id->id_text);
                    EnterVarList(VarList, tp, proclevel > 1 || (proclevel == 1 && !LateDecls));
                }
                else
                {
                    tdf->df_flags |= D_NOREG;
                    for (idp = VarList; idp; idp = idp->nd_next)
                    {
                        struct def* d = define(idp->nd_IDF, CurrentScope, D_VARIABLE);
                        if (d)
                        {
                            d->df_type = tp;
                            d->df_flags |= (D_SET | D_USED | D_NOREG);
                            if (tdf->var_name)
                            {
                                d->var_name = tdf->var_name;
                                d->df_flags |= D_TCINIT;
                                /* Turbo51: a byte of it (its low byte,
                                 * as Turbo Pascal reads it) */
                                d->var_byte = T51Narrow(tp);
                            }
                            else
                                d->var_off = tdf->var_off;
                        }
                    }
                    FreeNode(VarList);
                }
            }
            else
            {
                mark = CurrentScope->sc_def;
                EnterVarList(VarList, tp, proclevel > 1
                    || (proclevel == 1 && !LateDecls));
                if (init)
                {
                    struct def* d;
                    for (d = CurrentScope->sc_def; d && d != mark; d = d->df_nextinscope)
                    {
                        if (d->df_kind == D_VARIABLE)
                        {
                            if (init->nd_class == Link && tp != error_type
                                && ((tp->tp_fund == T_ARRAY && !IsTurboString(tp) && !IsDynArray(tp))
                                    || tp->tp_fund == T_RECORD))
                            {
                                if (d->var_name)
                                {
                                    d->df_flags |= (D_SET | D_NOREG | D_TCINIT);
                                    CodeTypedConstData(d, init);
                                }
                                else
                                {
                                    static int vtc_seq = 0;
                                    char tbuf[32];
                                    struct def tmpd;
                                    sprintf(tbuf, "_vtc%d", ++vtc_seq);
                                    memset(&tmpd, 0, sizeof(tmpd));
                                    tmpd.df_type = tp;
                                    tmpd.var_name = strdup(tbuf);
                                    CodeTypedConstData(&tmpd, init);
                                    d->var_init = MkLeaf(Name, &dot);
                                    d->var_init->nd_IDF = str2idf(tbuf, 1);
                                    d->var_init->nd_type = tp;
                                    d->df_flags |= D_SET;
                                }
                            }
                            else
                            {
                                d->var_init = init;
                                d->df_flags |= D_SET;
                            }
                        }
                    }
                    if (init->nd_class == Link)
                        FreeNode(init);
                }
            }
        }
    ;

/* ISO section 6.6.1, p. 108 */
ProcedureDeclaration
    {
        struct node* nd;
        struct type* tp;
        register struct scopelist* scl;
        register struct def* df;
        char* modname = 0;
        struct node* modnd = 0;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     *
     * ProcedureHeading without a FormalParameterList can be a
     * ProcedureIdentification, i.e. the IDENT used in the Heading is
     * also used in a "forward" declaration.
     */
        { open_scope(); }
    [
        ProcedureHeading(&nd, &tp)
        | CtorHeading(&nd, &tp)
    ]
    ';'
        {
            scl = CurrVis;
            close_scope(0);
        }
    [
        %while (!options['s'] && dot.tk_symb == IDENT
                && (is_routine_modifier(dot.TOK_IDF->id_text)
                    || oop_is_directive(dot.TOK_IDF->id_text)
                    || is_t51_proc_directive(dot.TOK_IDF->id_text)))
        IDENT
            { modname = dot.TOK_IDF->id_text; modnd = 0; }
        [
            /* Turbo51: Interrupt <vector>; Using <bank>; */
            ConstExpr(&modnd)
        ]?
            {
                if (is_t51_proc_directive(modname))
                    t51_proc_directive(modname, modnd);
            }
        ';'
    ]*
    [
        Directive
            {
                PendingProcName = 0;
                PendingAssembler = 0;
                DoDirective(dot.TOK_IDF, nd, tp, scl, 0);
            }
        |
            {
                df = DeclProc(nd, tp, scl);
                if (df && (df->df_kind & (D_PROCEDURE | D_FUNCTION)))
                    df->prc_asm = PendingAssembler;
                PendingAssembler = 0;
                oop_body_begin(df);
    #ifdef DBSYMTAB
                if (options['g'])
                    stb_string(df, D_PROCEDURE);
    #endif /* DBSYMTAB */
            }
        Block(df)
            {
                /* open_scope() is simulated in DeclProc() */
    #ifdef DBSYMTAB
                if (options['g'])
                    stb_string(df, D_PEND);
    #endif /* DBSYMTAB */
                oop_body_end(df);
                close_scope(1);
            }
    ]
    ;

/* constructor T.M[(params)] / destructor T.M[(params)] (oop.c) */
CtorHeading(struct node** pnd; register struct type** ptp;)
    {
        struct node* fpl;
        arith nb_pars;
        struct paramlist* pr = 0;
    }
    : [ CONSTRUCTOR | DESTRUCTOR ] IDENT
        { *pnd = MkLeaf(Name, &dot); }
    '.' IDENT
        { oop_impl_name(pnd, dot.TOK_IDF); }
    [
        FormalParameterList(&fpl)
            {
                nb_pars = EnterParamList(fpl, &pr);
                clear_heading_inuse();
                *ptp = proc_type(pr, nb_pars);
                FreeNode(fpl);
            }
        |
            {
                SelfParamType = 0;
                *ptp = proc_type((struct paramlist*)0, (arith)0);
            }
    ]
    ;

ProcedureHeading(struct node** pnd; register struct type** ptp;)
    {
        struct node* fpl;
    }
    : PROCEDURE IDENT
        { *pnd = MkLeaf(Name, &dot); }
    [
        '.' IDENT
            { oop_impl_name(pnd, dot.TOK_IDF); }
    ]?
    [
        FormalParameterList(&fpl)
            {
                arith nb_pars = 0;
                struct paramlist* pr = 0;

                if (!parlevel)
                {
                    /* procedure declaration */
                    nb_pars = EnterParamList(fpl, &pr);
                    clear_heading_inuse();
                }
                else
                    /* procedure parameter */
                    nb_pars = EnterParTypes(fpl, &pr);

                *ptp = proc_type(pr, nb_pars);
                FreeNode(fpl);
            }
        |
        /* empty */
            {
                SelfParamType = 0;
                *ptp = proc_type((struct paramlist*)0, (proclevel > 1) ? pointer_size : (arith)0);
            }
    ]
    ;

Directive
    :
    /* see also Functiondeclaration (6.6.2, p. 110)
     * Not actually an identifier but 'letter {letter | digit}'
     */
    IDENT
    ;

/* ISO section 6.6.1, p. 108 */
FunctionDeclaration
    {
        struct node* nd;
        struct type* tp;
        register struct scopelist* scl;
        register struct def* df;
        struct def* savefunc;
        struct def* saveres;
        char* modname = 0;
        struct node* modnd = 0;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     */
        { open_scope(); }
    FunctionHeading(&nd, &tp)
    ';'
        {
            scl = CurrVis;
            close_scope(0);
        }
    [
        %while (!options['s'] && dot.tk_symb == IDENT
                && (is_routine_modifier(dot.TOK_IDF->id_text)
                    || oop_is_directive(dot.TOK_IDF->id_text)
                    || is_t51_proc_directive(dot.TOK_IDF->id_text)))
        IDENT
            { modname = dot.TOK_IDF->id_text; modnd = 0; }
        [
            /* Turbo51: Assembler; (Using <bank>;) */
            ConstExpr(&modnd)
        ]?
            {
                if (is_t51_proc_directive(modname))
                    t51_proc_directive(modname, modnd);
            }
        ';'
    ]*
    [
        Directive
            {
                PendingResName = 0;
                PendingProcName = 0;
                PendingAssembler = 0;
                if (!tp)
                {
                    node_error(nd, "function \"%s\": illegal declaration", nd->nd_IDF->id_text);
                }
                else
                    DoDirective(dot.TOK_IDF, nd, tp, scl, 1);
            }
        |
            {
                if ((df = DeclFunc(nd, tp, scl)))
                {
                    df->prc_asm = PendingAssembler;
                    if (PendingResName)
                    {
                        df->prc_resname = PendingResName;
                        PendingResName = 0;
                    }
                    df->prc_res = -ResultType(df->df_type)->tp_size;
                    df->prc_bool = CurrentScope->sc_off = df->prc_res - int_size;
                    /* Turbo Pascal (FPC, Delphi): "result" names the
                     * function result inside the function; it is an
                     * ordinary variable at the result's stack offset.
                     */
                    savefunc = CurrentFuncDef;
                    saveres = CurrentResultDef;
                    CurrentFuncDef = df;
                    CurrentResultDef = 0;
                    oop_body_begin(df);
    #ifdef DBSYMTAB
                    if (options['g'])
                        stb_string(df, D_FUNCTION);
    #endif /* DBSYMTAB */
                }
            }
        Block(df)
            {
                PendingAssembler = 0;
                if (df)
                {
                    oop_body_end(df);
                    CurrentFuncDef = savefunc;
                    CurrentResultDef = saveres;
                }
                if (df)
                {
    #ifdef DBSYMTAB
                    if (options['g'])
                        stb_string(df, D_PEND);
    #endif /* DBSYMTAB */
                    EndFunc(df);
                }

                /* open_scope() is simulated in DeclFunc() */
                close_scope(1);
            }
    ]
    ;

FunctionHeading(struct node** pnd; register struct type** ptp;)
    {
        /*	This is the Function AND FunctionIdentification part.
        If it is a identification, *ptp is set to NULLTYPE.
    */
        struct node* fpl = NULLNODE;
        struct type* tp;
        struct paramlist* pr = 0;
        arith nb_pars = (proclevel > 1) ? pointer_size : 0;
    }
    : FUNCTION IDENT
        {
            *pnd = MkLeaf(Name, &dot);
            *ptp = NULLTYPE;
            if (!parlevel)
                PendingResName = 0;
        }
    [
        '.' IDENT
            { oop_impl_name(pnd, dot.TOK_IDF); }
    ]?
    [
        [
            FormalParameterList(&fpl)
                {
                    if (!parlevel)
                    {
                        /* function declaration */
                        nb_pars = EnterParamList(fpl, &pr);
                        clear_heading_inuse();
                    }
                    else
                        /* function parameter */
                        nb_pars = EnterParTypes(fpl, &pr);
                }
            |
            /* empty */
        ]
        [
            /* ISO 10206 explicit result variable name: function f(x: T) = r: R; */
            '=' IDENT
                {
                    if (options['s'])
                        error("explicit result variable name is not standard Pascal");
                    else if (!parlevel)
                        PendingResName = dot.TOK_IDF;
                }
        ]?
        ':'
        HeadingTypeIdentifier(&tp)
            {
                if (IsConstructed(tp) && (options['s'] || tp->tp_fund == T_FILE || (tp->tp_flags & T_HASFILE)))
                {
                    node_error(*pnd, "function has an illegal result type");
                    tp = error_type;
                }
                *ptp = func_type(pr, nb_pars, tp);
                FreeNode(fpl);
            }
    ]?
        { SelfParamType = 0; }
    ;

/* ISO section 6.4.2.1, p. 96 */
OrdinalType(struct type** ptp;)
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference states that a SubrangeType can start with an IDENT and
     * so can an OrdinalTypeIdentifier, and this is not LL(1).
     */
    TypeIdentifierOrSubrangeType(ptp)
    | EnumeratedType(ptp)
    ;

/* ISO section 6.4.2.3, p. 97 (plus FPC/Delphi explicit values: a = 1, b := 5) */
EnumeratedType(struct type** ptp;)
    {
        struct node* EnumList;
        arith i = (arith)1;
    }
    : '('
    EnumItemList(&EnumList)
    ')'
        {
            register struct type* tp = standard_type(T_ENUMERATION, word_align, word_size);

            *ptp = tp;
            EnterEnumList(EnumList, tp);
            if (tp->enm_enums == 0)
                *ptp = error_type;
            else if (tp->enm_lb >= 0)
                do
                {
                    if (ufit((arith)tp->enm_ncst - 1, i))
                    {
                        tp->tp_psize = i;
                        tp->tp_palign = i;
                        break;
                    }
                    i <<= 1;
                } while (i < word_size);
        }
    ;

EnumItemList(struct node** nd;)
    {
        register struct node* tnd;
        struct node* vnd;
    }
    : IDENT
        { *nd = tnd = MkLeaf(Name, &dot); }
    [
        [ '=' | BECOMES ]
        ConstSimpleExpr(&vnd)
            {
                if (options['s'])
                    error("explicit enumeration value is not standard Pascal");
                else if (BaseType(vnd->nd_type) != int_type)
                    node_error(vnd, "integer constant expected");
                else
                    tnd->nd_right = vnd;
            }
    ]?
    [
        %persistent
        ',' IDENT
            {
                tnd->nd_next = MkLeaf(Name, &dot);
                tnd = tnd->nd_next;
            }
        [
            [ '=' | BECOMES ]
            ConstSimpleExpr(&vnd)
                {
                    if (options['s'])
                        error("explicit enumeration value is not standard Pascal");
                    else if (BaseType(vnd->nd_type) != int_type)
                        node_error(vnd, "integer constant expected");
                    else
                        tnd->nd_right = vnd;
                }
        ]?
    ]*
    ;

IdentifierList(struct node** nd;)
    {
        register struct node* tnd;
    }
    : IDENT
        { *nd = tnd = MkLeaf(Name, &dot); }
    [
        %persistent
        ',' IDENT
            {
                tnd->nd_next = MkLeaf(Name, &dot);
                tnd = tnd->nd_next;
            }
    ]*
    ;

/* ISO section 6.4.3.2, p. 98 */
/* Turbo Pascal object and Delphi/FPC class types (oop.c) */
ObjectType(struct type** ptp;)
    {
        struct objinfo* oi = 0;
        int hasbody = 0;
    }
    : IDENT
        {
            if (LLsymb != OF)
                oi = oop_begin(dot.TOK_IDF);
            else
                TypeDefIdf = 0;
        }
    [
        /* class of T: a class reference */
        OF IDENT
            { *ptp = oop_classref_type(); }
    |
        [
            '(' IDENT
                { oop_parent(oi, dot.TOK_IDF); }
            [
                ',' IDENT
            ]*
            ')'
        ]?
            { oop_parent_done(oi); }
        [
            /* no body: "TFoo = class;" or "EBar = class(Exception);" */
            %if (dot.tk_symb != ';')
            ObjectMembers(oi)
            END
                { hasbody = 1; }
            |
        ]
            { *ptp = oop_end(oi, hasbody); }
    ]
    ;

ObjectMembers(struct objinfo* oi;)
    {
        struct node* fl;
        struct type* tp;
    }
    : [
        %if (dot.tk_symb == IDENT && oop_is_member_kw(dot.TOK_IDF->id_text) == 1)
        IDENT		/* private, public, ... */
        |
        CONSTRUCTOR MethodDecl(oi, M_CTOR)
        |
        DESTRUCTOR MethodDecl(oi, M_DTOR)
        |
        /* the first member, read ahead before the lexer knew */
        %if (dot.tk_symb == IDENT && !strcmp(dot.TOK_IDF->id_text, "constructor"))
        IDENT MethodDecl(oi, M_CTOR)
        |
        %if (dot.tk_symb == IDENT && !strcmp(dot.TOK_IDF->id_text, "destructor"))
        IDENT MethodDecl(oi, M_DTOR)
        |
        %if (dot.tk_symb == IDENT && oop_is_member_kw(dot.TOK_IDF->id_text) == 4)
        IDENT PropertyDecl(oi)
        |
        %if (dot.tk_symb == IDENT && oop_is_member_kw(dot.TOK_IDF->id_text) == 5)
        IDENT		/* class method or class variable */
        [
            PROCEDURE MethodDecl(oi, M_CLASSM)
            | FUNCTION MethodDecl(oi, M_CLASSM)
            | VAR
            | IDENT PropertyDecl(oi)
        ]
        | PROCEDURE MethodDecl(oi, 0)
        | FUNCTION MethodDecl(oi, 0)
        | TYPE		/* FPC: nested types (declared in the enclosing scope) */
        TypeDefinition ';'
        [
            %while (dot.tk_symb == IDENT && !oop_is_member_kw(dot.TOK_IDF->id_text))
            TypeDefinition ';'
        ]*
        | CONST
        ConstantDefinition ';'
        [
            %while (dot.tk_symb == IDENT && !oop_is_member_kw(dot.TOK_IDF->id_text))
            ConstantDefinition ';'
        ]*
        | VAR
        | IdentifierList(&fl) ':' TypeDenoter(&tp)
            { oop_fields(oi, fl, tp); }
        [ ';' ]?
    ]*
    ;

MethodDecl(struct objinfo* oi; int mk;)
    {
        struct node* nd;
        struct node* fpl = NULLNODE;
        struct type* rtp = NULLTYPE;
        struct type* tp;
        struct scopelist* scl;
    }
    : IDENT
        {
            nd = MkLeaf(Name, &dot);
            open_heading_scope();
        }
    [
        FormalParameterList(&fpl)
    ]?
    [
        ':' HeadingTypeIdentifier(&rtp)
    ]?
        {
            tp = oop_method_type(oi, mk, fpl, rtp);
            clear_heading_inuse();
            scl = CurrVis;
            close_scope(0);
        }
    ';'
    [
        %while (dot.tk_symb == IDENT && oop_is_directive(dot.TOK_IDF->id_text))
        IDENT
            { mk |= oop_directive(dot.TOK_IDF->id_text); }
        [
            STRING | INTEGER | IDENT
        ]?
        ';'
    ]*
        { oop_add_method(oi, nd, tp, scl, mk); }
    ;

PropertyDecl(struct objinfo* oi;)
    {
        struct idf* pn;
        struct idf* rd = 0;
        struct idf* wr = 0;
        struct idf* kw;
        struct type* tp = NULLTYPE;
        struct node* fpl;
    }
    : IDENT
        { pn = dot.TOK_IDF; }
    [
        /* array property: the access methods take the indices */
        '['
            { fpl = MkLeaf(Link, &dot); }
        FormalParameterSection(fpl)
        [
            ';'
                {
                    FreeNode(fpl);
                    fpl = MkLeaf(Link, &dot);
                }
            FormalParameterSection(fpl)
        ]*
        ']'
            { FreeNode(fpl); }
    ]?
    [
        ':' TypeIdentifier(&tp)
    ]?
    [
        IDENT
            { kw = dot.TOK_IDF; }
        [
            %if (oop_propkw_arg(kw->id_text))
            [
                IDENT
                    {
                        if (!strcmp(kw->id_text, "read"))
                            rd = dot.TOK_IDF;
                        else if (!strcmp(kw->id_text, "write"))
                            wr = dot.TOK_IDF;
                    }
                | INTEGER
                | STRING
                | '-' INTEGER
            ]
            |
        ]
    ]*
    ';'
    [
        %while (dot.tk_symb == IDENT && !strcmp(dot.TOK_IDF->id_text, "default"))
        IDENT ';'
    ]*
        { oop_property(oi, pn, tp, rd, wr); }
    ;

StructuredType(struct type** ptp;)
    {
        unsigned short packed = 0;
    }
    : [
        PACKED
            { packed = T_PACKED; }
    ]?
    UnpackedStructuredType(ptp, packed)
    ;

/* Turbo51 (lookup.c, T51Bytes): arrays and records are packed, so that a
 * Byte in them is one byte */
UnpackedStructuredType(struct type** ptp; unsigned short packed;)
    : ArrayType(ptp, packed | (T51Bytes() ? T_PACKED : 0))
    | RecordType(ptp, packed | (T51Bytes() ? T_PACKED : 0))
    | SetType(ptp, packed)
    | FileType(ptp)
    ;

/* ISO section 6.4.3.2, p. 98 */
ArrayType(struct type** ptp; unsigned short packed;)
    {
        struct type* tp;
        register struct type* tp2;
    }
    : ARRAY
    [
        '['
        Indextype(&tp)
            {
                *ptp = tp2 = construct_type(T_ARRAY, tp);
                tp2->tp_flags |= packed;
            }
        [
            %persistent
            ','
            Indextype(&tp)
                {
                    tp2->arr_elem = construct_type(T_ARRAY, tp);
                    tp2 = tp2->arr_elem;
                    tp2->tp_flags |= packed;
                }
        ]*
        ']' OF
        ComponentType(&tp)
            {
                tp2->arr_elem = tp;
                ArraySizes(*ptp);
                if (tp->tp_flags & T_HASFILE)
                    (*ptp)->tp_flags |= T_HASFILE;
            }
        |
        OF
        ComponentType(&tp)
            {
                if (options['s'])
                {
                    error("dynamic arrays are not standard Pascal");
                    *ptp = error_type;
                }
                else
                {
                    *ptp = dyn_array_type(tp);
                    if (tp->tp_flags & T_HASFILE)
                        (*ptp)->tp_flags |= T_HASFILE;
                }
            }
    ]
    ;

Indextype(struct type** ptp;)
    : OrdinalType(ptp)
    ;

ComponentType(struct type** ptp;)
    : TypeDenoter(ptp)
    ;

/* ISO section 6.4.3.3, p. 99 */
RecordType(struct type** ptp; unsigned short packed;)
    {
        register struct scope* scope;
        register struct def* df;
        struct selector* sel = 0;
        arith size = 0;
        int xalign = struct_align;
        struct rec_ctx rctx;
    }
    : RECORD
        {
            open_scope(); /* scope for fields of record */
            scope = CurrentScope;
            close_scope(0);
            rctx.refs = 0;
            rctx.prev = cur_rec_ctx;
            cur_rec_ctx = &rctx;
        }
    FieldList(scope, &size, &xalign, packed, &sel)
        {
            cur_rec_ctx = rctx.prev;
            if (options['s'])
            {
                struct rec_ref* rr = rctx.refs;
                while (rr)
                {
                    struct rec_ref* nxt = rr->next;
                    for (df = scope->sc_def; df; df = df->df_nextinscope)
                    {
                        if (df->df_idf == rr->id)
                        {
                            error("identifier \"%s\" already used in this record scope",
                                  rr->id->id_text);
                            break;
                        }
                    }
                    free(rr);
                    rr = nxt;
                }
            }
            if (size == 0)
            {
                warning("empty record declaration");
                size = 1;
            }
            *ptp = standard_type(T_RECORD, xalign, size);
            if (word_size % (*ptp)->tp_psize != 0)
            {
                /* EM loi/sti require size to divide or be a multiple of word_size. */
                (*ptp)->tp_psize = (*ptp)->tp_size;
                (*ptp)->tp_palign = word_align;
            }
            else if ((*ptp)->tp_palign < (*ptp)->tp_psize)
                (*ptp)->tp_palign = (*ptp)->tp_psize;
            (*ptp)->rec_scope = scope;
            (*ptp)->rec_sel = sel;
            (*ptp)->tp_flags |= packed;

            /* copy the file component flag */
            df = scope->sc_def;
            while (df && !(df->df_type->tp_flags & T_HASFILE))
                df = df->df_nextinscope;

            if (df)
                (*ptp)->tp_flags |= T_HASFILE;
        }
    END
    ;

FieldList(
    struct scope* scope; arith* cnt; int* palign; unsigned short packed; struct selector** sel;)
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     * Those irritating, annoying (Siklossy !!) semicolons.
     */

    /* empty */
    | FixedPart(scope, cnt, palign, packed, sel)
    | VariantPart(scope, cnt, palign, packed, sel)
    ;

FixedPart(
    struct scope* scope; arith* cnt; int* palign; unsigned short packed; struct selector** sel;)
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     * Again those frustrating semicolons !!
     */
    RecordSection(scope, cnt, palign, packed)
    FixedPartTail(scope, cnt, palign, packed, sel)
    ;

FixedPartTail(
    struct scope* scope; arith* cnt; int* palign; unsigned short packed; struct selector** sel;)
    :
    /* This is a new rule because the grammar specified by the standard
     * is not exactly LL(1).
     * We see the light at the end of the tunnel !
     */

    /* empty */
    | %default
    ';'
    [
        /* empty */
        | VariantPart(scope, cnt, palign, packed, sel)
        | RecordSection(scope, cnt, palign, packed)
        FixedPartTail(scope, cnt, palign, packed, sel)
    ]
    ;

RecordSection(struct scope* scope; arith* cnt; int* palign; unsigned short packed;)
    {
        struct node* FldList;
        struct type* tp;
    }
    : IdentifierList(&FldList)
    ':'
    TypeDenoter(&tp)
        {
            *palign = lcm(*palign, packed ? tp->tp_palign : word_align);
            EnterFieldList(FldList, tp, scope, cnt, packed);
        }
    ;

VariantPart(
    struct scope* scope; arith* cnt; int* palign; unsigned short packed; struct selector** sel;)
    {
        struct type* tp;
        struct def* df = 0;
        struct idf* id = 0;
        arith tcnt, max;
        register arith ncst = 0; /* the number of values of the tagtype */
        register struct selector** sp;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     * We're almost there !!
     */

        {
            *sel = (struct selector*)malloc(sizeof(struct selector));
            if (!*sel)
                fatal("out of memory");
            (*sel)->sel_type = 0;
            (*sel)->sel_ncst = 0;
            (*sel)->sel_lb = 0;
            (*sel)->sel_ptrs = 0;
            (*sel)->sel_list = 0;
        }
    CASE
    VariantSelector(&tp, &id)
        {
            if (id)
                df = define(id, scope, D_FIELD);
            /* ISO 6.4.3.3 (p. 100)
             * The standard permits the integertype as tagtype, but demands that the set
             * of values denoted by the case-constants is equal to the set of values
             * specified by the tagtype.
             */
            if (!(tp->tp_fund & T_INDEX))
            {
                error("illegal type in variant");
                tp = error_type;
            }
            else
            {
                arith lb, ub;

                getbounds(tp, &lb, &ub);
                /* Cap the flat tagvalue table to avoid multi-gigabyte allocations
                 * on 64-bit hosts when a 32-bit integer tag type is used; ISO 6.4.3.3
                 * requires every value of the tag-type to be listed explicitly.
                 */
                /* The span can exceed LONG_MAX on a 32-bit host (including
                 * Wasm). Unsigned subtraction is defined after ordering the bounds. */
                if (ub < lb || ((unsigned long)ub - (unsigned long)lb >= 65536UL && options['s']))
                {
                    error("range of variant tag too wide");
                    tp = error_type;
                }
                else if ((unsigned long)ub - (unsigned long)lb >= 65536UL)
                {
                    /* Non-strict mode: keep sel_ptrs = 0 and store variant
                     * case tags in the sparse sel_list instead of allocating
                     * a flat table of 2^32 pointers.
                     */
                    (*sel)->sel_ptrs = 0;
                    (*sel)->sel_ncst = 0;
                    (*sel)->sel_lb = lb;
                }
                else
                {
                    ncst = ub - lb + 1;
                    /* initialize selector */
                    (*sel)->sel_ptrs
                        = (struct selector**)malloc((size_t)ncst * sizeof(struct selector*));
                    if (!(*sel)->sel_ptrs)
                        fatal("out of memory");
                    (*sel)->sel_ncst = ncst;
                    (*sel)->sel_lb = lb;

                    /* initialize tagvalue-table */
                    sp = (*sel)->sel_ptrs;
                    while (ncst--)
                        *sp++ = *sel;
                }
            }
            (*sel)->sel_type = tp;
            if (df)
            {
                df->df_type = tp;
                df->fld_flags |= packed ? (F_PACKED | F_SELECTOR) : F_SELECTOR;
                df->fld_off = align(*cnt, packed ? tp->tp_palign : tp->tp_align);
                *cnt = df->fld_off + (packed ? tp->tp_psize : tp->tp_size);
            }
            tcnt = *cnt;
        }
    OF
    Variant(scope, &tcnt, palign, packed, *sel)
        { max = tcnt; }
    VariantTail(scope, &tcnt, &max, cnt, palign, packed, *sel)
        {
            *cnt = max;
            if ((sp = (*sel)->sel_ptrs))
            {
                int errflag = 0;

                ncst = (*sel)->sel_ncst;
                while (ncst--)
                    if (*sp == *sel)
                    {
                        *sp++ = 0;
                        errflag = 1;
                    }
                    else
                        *sp++;
                if (errflag && options['s'])
                    error("record variant part: each tagvalue must have a variant");
            }
        }
    ;

VariantTail(struct scope* scope;
            arith* tcnt;
            arith* max;
            arith* cnt;
            int* palign;
            unsigned short packed;
            struct selector* sel;)
    :
    /* This is a new rule because the grammar specified by the standard
     * is not exactly LL(1).
     * At last, the garden of Eden !!
     */

    /* empty */
    | %default
    ';'
    [
        /* empty */
        |
            { *tcnt = *cnt; }
        Variant(scope, tcnt, palign, packed, sel)
            { if (*tcnt > *max) *max = *tcnt; }
        VariantTail(scope, tcnt, max, cnt, palign, packed, sel)
    ]
    ;

VariantSelector(struct type** ptp; register struct idf** pid;)
    {
        struct node *nd, *nd2;
    }
    :
    /* This is a changed rule, because the grammar as specified in the
     * reference is not LL(1), and this gives conflicts.
     */

    %prefer
    IDENT
        { nd = MkLeaf(Name, &dot); }
    [
        /* Old fashioned ! at this point the IDENT represents
         * the TagType
         */
            {
                warning("old-fashioned syntax ':' missing");
                chk_type_id(ptp, nd);
                FreeNode(nd);
            }
        |
        /* Extended/Turbo Pascal subrange variant tag: case lo..hi of */
        UPTO
        ConstSimpleExpr(&nd2)
            {
                if (options['s'])
                    error("subrange variant tag is not standard Pascal");
                (void)ChkConstant(nd);
                *ptp = subr_type(nd, nd2);
                FreeNode(nd);
                FreeNode(nd2);
            }
        |
        /* IDENT is now the TagField */
        ':'
        TypeIdentifier(ptp)
            {
                *pid = nd->nd_IDF;
                FreeNode(nd);
            }
    ]
    |
    Constant(&nd)
    UPTO
    ConstSimpleExpr(&nd2)
        {
            if (options['s'])
                error("subrange variant tag is not standard Pascal");
            *ptp = subr_type(nd, nd2);
            FreeNode(nd);
            FreeNode(nd2);
        }
    ;

Variant(struct scope* scope; arith* cnt; int* palign; unsigned short packed; struct selector* sel;)
    {
        struct node* nd;
        struct selector* sel1 = 0;
    }
    : CaseConstantList(&nd)
    ':' '('
    FieldList(scope, cnt, palign, packed, &sel1)
    ')'
        {
            TstCaseConstants(nd, sel, sel1);
            FreeNode(nd);
        }
    ;

CaseConstantList(struct node** nd;)
    {
        struct node* nd1;
    }
    : Constant(&nd1)
        { *nd = nd1; }
    [
        %persistent
        ','
        Constant(&(nd1->nd_next))
            { nd1 = nd1->nd_next; }
    ]*
    ;

/* ISO section 6.4.3.4, p. 101 */
SetType(struct type** ptp; unsigned short packed;)
    : SET OF
    OrdinalType(ptp)
        { *ptp = set_type(*ptp, packed); }
    ;

/* ISO section 6.4.3.5, p. 101 (plus Turbo/FPC untyped "file") */
FileType(struct type** ptp;)
    : FILET
        {
            *ptp = construct_type(T_FILE, NULLTYPE);
            (*ptp)->tp_flags |= T_HASFILE;
        }
    [
        OF
        ComponentType(&(*ptp)->next)
            {
                if ((*ptp)->next->tp_flags & T_HASFILE)
                {
                    error("file type has an illegal component type");
                    (*ptp)->next = error_type;
                }
                else
                {
                    if ((*ptp)->next->tp_size > file_bufsize())
                        (*ptp)->tp_size = (*ptp)->tp_psize
                            = (*ptp)->next->tp_size + file_size() - file_bufsize();
                }
            }
        |
        /* Turbo Pascal / FPC untyped file: var f: file; */
            {
                if (options['s'])
                    error("untyped file type is not standard Pascal");
                (*ptp)->next = char_type;
            }
    ]
    ;

/* ISO section 6.4.4, p. 103 */
PointerType(struct type** ptp;)
    {
        register struct node* nd;
        register struct def* df;
    }
    : '^'
        { *ptp = construct_type(T_POINTER, NULLTYPE); }
    IDENT
        {
            nd = MkLeaf(Name, &dot);
            rec_note_ref(nd->nd_IDF);
            df = lookup(nd->nd_IDF, CurrentScope, D_INUSE);
            /* if( !df && CurrentScope == GlobalScope)
                df = lookup(nd->nd_IDF, PervasiveScope, D_INUSE);
            */
            if (in_type_defs && (!df || (df->df_kind & (D_ERROR | D_FORWTYPE))))
                /* forward declarations only in typedefintion
                   part
                */
                Forward(nd, *ptp);
            else
            {
                chk_type_id(&(*ptp)->next, nd);
                FreeNode(nd);
            }
        }
    ;

/* ISO section 6.6.3.1, p. 112 */
FormalParameterList(struct node** pnd;)
    {
        struct node* nd;
    }
    : '('
    [
        /* Turbo Pascal / FPC empty parameter list: procedure p(); */
        {
            if (options['s'])
                error("empty parameter list is not standard Pascal");
            *pnd = NULLNODE;
        }
        |
            { *pnd = nd = MkLeaf(Link, &dot); }
        FormalParameterSection(nd)
        [
            %persistent
                {
                    nd->nd_right = MkLeaf(Link, &dot);
                    nd = nd->nd_right;
                }
            ';'
            FormalParameterSection(nd)
        ]*
    ]
    ')'
    ;

FormalParameterSection(struct node* nd;)
    {
        struct node *defval = NULLNODE;
        struct node *tnd;
        struct idf *first_id = 0;
    }
    :
    /* This is a changed rule, because the grammar as specified
     * in the reference is not LL(1), and this gives conflicts.
     */
        { /* kind of parameter */ nd->nd_INT = 0; }
    [
        [
            /* ValueParameterSpecification, or Delphi/FPC "out" parameter */
                { nd->nd_INT = (D_VALPAR | D_SET); }
            IDENT
                {
                    first_id = dot.TOK_IDF;
                    nd->nd_left = tnd = MkLeaf(Name, &dot);
                }
            [
                IdentifierList(&(nd->nd_left))
                    {
                        FreeNode(tnd);
                        if (!options['s'] && strcmp(first_id->id_text, "out") == 0)
                            nd->nd_INT = (D_VARPAR | D_USED);
                        else if (!options['s'] && strcmp(first_id->id_text, "protected") == 0)
                            nd->nd_INT = (D_VALPAR | D_SET | D_CONSTPAR);
                        else
                            error("':' or ',' expected in parameter list");
                    }
                |
                [
                    %persistent
                    ',' IDENT
                        {
                            tnd->nd_next = MkLeaf(Name, &dot);
                            tnd = tnd->nd_next;
                        }
                ]*
            ]
            |
            /* VariableParameterSpecification */
            VAR
                { nd->nd_INT = (D_VARPAR | D_USED); }
            IdentifierList(&(nd->nd_left))
            |
            /* Turbo Pascal / Delphi read-only const parameter */
            CONST
                {
                    if (options['s'])
                        error("const parameter is not standard Pascal");
                    nd->nd_INT = (D_VALPAR | D_SET | D_CONSTPAR);
                }
            IdentifierList(&(nd->nd_left))
        ]
        ':'
        [
            /* ISO section 6.6.3.7.1, p. 115 */
            /* ConformantArrayParameterSpecification */
            ConformantArraySchema(&(nd->nd_type))
            | TypeIdentifier(&(nd->nd_type))
        ]
        [
            /* Turbo51: "Adr: Byte XDATA", where the parameter lives
             * (ACK keeps parameters on its stack, in XDATA) */
            %while (!options['s'] && dot.tk_symb == IDENT && is_memory_type(dot.TOK_IDF->id_text))
            IDENT
        ]*
            {
                if (nd->nd_type->tp_flags & T_HASFILE && (nd->nd_INT & D_VALPAR))
                {
                    error("value parameter can't have a filecomponent");
                    nd->nd_type = error_type;
                }
            }
        [
            /* FPC / Delphi default parameter value */
            '='
            ConstExpr(&defval)
                {
                    if (options['s'])
                        error("default parameter value is not standard Pascal");
                    else if (nd->nd_INT & D_VARPAR)
                        error("var/out parameter cannot have a default value");
                    else if (nd->nd_type != error_type && defval->nd_type != error_type
                             && !TstAssCompat(nd->nd_type, defval->nd_type))
                        node_error(defval, "type incompatibility in default parameter value");
                    else if (nd->nd_left)
                    {
                        struct node* idp;
                        for (idp = nd->nd_left; idp; idp = idp->nd_next)
                        {
                            struct node* cp = MkLeaf(defval->nd_class, &defval->nd_token);
                            *cp = *defval;
                            cp->nd_left = cp->nd_right = NULLNODE;
                            idp->nd_right = cp;
                        }
                    }
                    FreeNode(defval);
                    defval = NULLNODE;
                }
        ]?
        | ProceduralParameterSpecification(&(nd->nd_left), &(nd->nd_type))
            { nd->nd_INT = (D_VALPAR | D_SET); }
        | FunctionalParameterSpecification(&(nd->nd_left), &(nd->nd_type))
            { nd->nd_INT = (D_VALPAR | D_SET); }
    ]
    ;

ProceduralParameterSpecification(struct node** pnd; register struct type** ptp;)
    :
        { parlevel++; }
    ProcedureHeading(pnd, ptp)
        { parlevel--; }
    ;

FunctionalParameterSpecification(struct node** pnd; register struct type** ptp;)
    :
        { parlevel++; }
    FunctionHeading(pnd, ptp)
        {
            parlevel--;
            if (!*ptp)
            {
                node_error(*pnd, "illegal function parameter declaration");
                *ptp = error_type;
            }
        }
    ;

ConformantArraySchema(struct type** ptp;)
    : PackedConformantArraySchema(ptp)
    | %default
    UnpackedConformantArraySchema(ptp)
    ;

PackedConformantArraySchema(struct type** ptp;)
    {
        struct type* tp;
    }
    : PACKED ARRAY
        {
            tp = construct_type(T_ARRAY, NULLTYPE);
            tp->tp_flags |= T_PACKED;
        }
    '['
    Index_TypeSpecification(ptp, tp)
        { tp->next = *ptp; }
    ']' OF
    TypeIdentifier(ptp)
        {
            if ((*ptp)->tp_flags & T_HASFILE)
                tp->tp_flags |= T_HASFILE;
            tp->arr_elem = *ptp;
            *ptp = tp;
        }
    ;

UnpackedConformantArraySchema(struct type** ptp;)
    {
        struct type *tp, *tp2;
    }
    : ARRAY
    [
        '['
            { *ptp = tp = construct_type(T_ARRAY, NULLTYPE); }
        Index_TypeSpecification(&tp2, tp)
            { tp->next = tp2; }
        [
                {
                    tp->arr_elem = construct_type(T_ARRAY, NULLTYPE);
                    tp = tp->arr_elem;
                }
            ';'
            Index_TypeSpecification(&tp2, tp)
                { tp->next = tp2; }
        ]*
        ']' OF
        [
            TypeIdentifier(&tp2)
            | ConformantArraySchema(&tp2)
        ]
            {
                if (tp2->tp_flags & T_HASFILE)
                    (*ptp)->tp_flags |= T_HASFILE;
                tp->arr_elem = tp2;
            }
        |
        OF
        [
            TypeIdentifier(&tp2)
            | ConformantArraySchema(&tp2)
        ]
            {
                if (options['s'])
                {
                    error("open array parameters are not standard Pascal");
                    *ptp = error_type;
                }
                else
                {
                    *ptp = dyn_array_type(tp2);
                    if (tp2->tp_flags & T_HASFILE)
                        (*ptp)->tp_flags |= T_HASFILE;
                }
            }
    ]
    ;

Index_TypeSpecification(struct type** ptp; register struct type* tp;)
    {
        register struct def *df1, *df2;
    }
    : IDENT
        {
            if ((df1 = define(dot.TOK_IDF, CurrentScope, D_LBOUND)))
            {
                df1->bnd_type = tp; /* type conf. array */
                df1->df_flags |= D_SET;
            }
        }
    UPTO IDENT
        {
            if ((df2 = define(dot.TOK_IDF, CurrentScope, D_UBOUND)))
            {
                df2->bnd_type = tp; /* type conf. array */
                df2->df_flags |= D_SET;
            }
        }
    ':'
    TypeIdentifier(ptp)
        {
            if (!bounded(*ptp) && (*ptp)->tp_fund != T_INTEGER)
            {
                error("Indextypespecification: illegal type");
                *ptp = error_type;
            }
            if (df1)
                df1->df_type = *ptp;
            if (df2)
                df2->df_type = *ptp;
        }
    ;
