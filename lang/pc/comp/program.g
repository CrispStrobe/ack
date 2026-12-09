/*
 * Reformat from the repository root (requires clang-format):
 *
 *     python3 util/LLgen/formatter.py -i lang/pc/comp/program.g
 */

/* The grammar of ISO-Pascal as given by the specification, BS6192: 1982. */

{
    #include "parameters.h"
    #include <alloc.h>
    #include <em_arith.h>
    #include <em_label.h>
    #include <em_code.h>
    #include <stb.h>

    #include "LLlex.h"
    #include "def.h"
    #include "f_info.h"
    #include "idf.h"
    #include "main.h"
    #include "node.h"
    #include "scope.h"
    #include "enter.h"
    #include "error.h"
    #include "code.h"
    #include "progs.h"
    #include <string.h>
    #ifdef DBSYMTAB
        #include "stab.h"
    #endif

    static int is_builtin_unit(const char* name)
    {
        return strcmp(name, "system") == 0
            || strcmp(name, "sysutils") == 0
            || strcmp(name, "math") == 0
            || strcmp(name, "strutils") == 0
            || strcmp(name, "dateutils") == 0
            || strcmp(name, "crt") == 0
            || strcmp(name, "dos") == 0
            || strcmp(name, "types") == 0
            || strcmp(name, "classes") == 0;
    }
}

%lexical LLlex;
%start LLparse, Program;

/* ISO section 6.10, p. 137 */
Program
    {
        struct def* df;
        arith dummy;
    }
    : ProgramHeading(&df)
    ';'
    UsesClause?
    Block(df)
    '.'
        {
    #ifdef DBSYMTAB
            if (options['g'])
            {
                C_ms_stb_cst(df->df_idf->id_text, N_MAIN, 0, (arith)0);
                stb_string(df, D_END);
            }
    #endif /* DBSYMTAB */
        }
    |
        {
            df = new_def();
            df->df_idf = str2idf(FileName, 1);
            df->df_kind = D_MODULE;
            open_scope();
            GlobalScope = CurrentScope;
            df->prc_vis = CurrVis;
            if (!options['s'])
            {
                EnterImplicitStdFiles();
                make_extfl();
            }
        }
    UsesClause?
    Module(df, &dummy)
    [
        /* Turbo Pascal / FreePascal extension: program heading may be omitted. */
            {
                if (options['s'])
                    error("program heading missing");
                else
                {
                    program = df;
                    df->df_kind = D_PROGRAM;
                    if (!err_occurred)
                        dummy = CodeBeginBlock(df);
                }
            }
        CompoundStatement
        '.'
            {
                if (!err_occurred)
                    CodeEndBlock(df, dummy);
                EndBlock(df);
                FreeNode(BlockScope->sc_lablist);
            }
    ]?
    ;

ProgramHeading(struct def** df;)
    : PROGRAM IDENT
        {
            program = *df = new_def();
            (*df)->df_idf = dot.TOK_IDF;
            (*df)->df_kind = D_PROGRAM;
            open_scope();
            GlobalScope = CurrentScope;
            (*df)->prc_vis = CurrVis;
    #ifdef DBSYMTAB
            if (options['g'])
                stb_string(*df, D_MODULE);
    #endif /* DBSYMTAB */
        }
    [
        /* FPC/Turbo tolerance: dotted program name such as "program foo.pas;" */
        '.' IDENT
            {
                if (options['s'])
                    error("dotted program name is not standard Pascal");
            }
    ]?
    [
        '(' ProgramParameters ')'
            { make_extfl(); }
        |
        /* Turbo Pascal extension: a heading without program
         * parameters implicitly provides input and output.
         */
            {
                if (!options['s'])
                {
                    EnterImplicitStdFiles();
                    make_extfl();
                }
            }
    ]
    ;

ProgramParameters
    {
        struct node* Proglist;
    }
    : IdentifierList(&Proglist)
        { EnterProgList(Proglist); }
    ;

/* Turbo Pascal / FreePascal uses clause for built-in standard units.
 * Accepts dotted Delphi-style unit names such as System.SysUtils.
 */
UsesClause
    {
        struct idf* last_id;
    }
    : IDENT
        {
            if (options['s'])
                error("uses clause is not standard Pascal");
            else if (strcmp(dot.TOK_IDF->id_text, "uses") != 0)
                error("\"%s\": unexpected identifier before block", dot.TOK_IDF->id_text);
        }
    IDENT
        { last_id = dot.TOK_IDF; }
    [
        '.' IDENT
            { last_id = dot.TOK_IDF; }
    ]*
        {
            if (!options['s'] && last_id && !is_builtin_unit(last_id->id_text))
                error("unit \"%s\" not found", last_id->id_text);
        }
    [
        ','
        IDENT
            { last_id = dot.TOK_IDF; }
        [
            '.' IDENT
                { last_id = dot.TOK_IDF; }
        ]*
            {
                if (!options['s'] && last_id && !is_builtin_unit(last_id->id_text))
                    error("unit \"%s\" not found", last_id->id_text);
            }
    ]*
    ';'
    ;
