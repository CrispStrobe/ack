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
    #include "input.h"
    #include "builtinunit.h"
    #include <stdio.h>
    #include <stdlib.h>
    #include <ctype.h>
    #include <string.h>
    #include <dirent.h>
    #include <strings.h>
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
            || strcmp(name, "classes") == 0
            /* FPC runtime helpers with no effect on these targets */
            || strcmp(name, "cthreads") == 0
            || strcmp(name, "cmem") == 0
            || strcmp(name, "heaptrc") == 0
            || strcmp(name, "lineinfo") == 0
            || strcmp(name, "objpas") == 0;
    }

    /* FPC ignores whatever follows the final "end." (Rosetta Code
     * listings often append the program's output there): the next token
     * the lexer reads is the end of the file.
     */
    static void stop_after_final_dot(void)
    {
        if (!options['s'])
            lex_stop_at_eof = 1;
    }

    static int str_ieq(const char* a, const char* b)
    {
        while (*a && *b)
        {
            if (tolower((unsigned char)*a) != tolower((unsigned char)*b))
                return 0;
            a++;
            b++;
        }
        return *a == '\0' && *b == '\0';
    }

    /* Search dir for <unitname>.pas or <unitname>.p (case-insensitive). */
    static int find_unit_in_dir(const char* dir, const char* uname, char* out, size_t outsz)
    {
        DIR* dp = opendir(dir);
        struct dirent* de;
        char want1[128], want2[128], want3[128];

        if (!dp)
            return 0;
        snprintf(want1, sizeof(want1), "%s.pas", uname);
        snprintf(want2, sizeof(want2), "%s.p", uname);
        snprintf(want3, sizeof(want3), "%s.pp", uname);
        while ((de = readdir(dp)) != NULL)
        {
            if (str_ieq(de->d_name, want1) || str_ieq(de->d_name, want2)
                || str_ieq(de->d_name, want3))
            {
                snprintf(out, outsz, "%s/%s", dir, de->d_name);
                closedir(dp);
                return 1;
            }
        }
        closedir(dp);
        return 0;
    }

    /* Extract the interface .. implementation slice of a unit source file,
     * returning a newly allocated buffer ending with " implementation " so
     * UnitInterfaceDecls(1) stops cleanly before returning to the main stream.
     */
    static char* load_unit_interface_text(const char* uname, int* out_len)
    {
        char dir[1024], path[1200];
        const char* slash;
        FILE* fp;
        long fsz;
        char* src;
        size_t nread, i;
        long iface_end = -1, impl_start = -1;

        if (FileName && (slash = strrchr(FileName, '/')) != NULL)
        {
            size_t dlen = (size_t)(slash - FileName);
            if (dlen >= sizeof(dir))
                dlen = sizeof(dir) - 1;
            memcpy(dir, FileName, dlen);
            dir[dlen] = '\0';
        }
        else
            strcpy(dir, ".");

        if (!find_unit_in_dir(dir, uname, path, sizeof(path))
            && (strcmp(dir, ".") == 0 || !find_unit_in_dir(".", uname, path, sizeof(path))))
        {
            /* the source may be a symlink to a file elsewhere */
            char real[1024];
            char* rslash;
#ifdef _WIN32
            if (!FileName || !_fullpath(real, FileName, sizeof(real)))
                return NULL;
            rslash = strrchr(real, '\\');
            if (!rslash || (strrchr(real, '/') && strrchr(real, '/') > rslash))
                rslash = strrchr(real, '/');
            if (!rslash)
                return NULL;
#else
            if (!FileName || !realpath(FileName, real) || !(rslash = strrchr(real, '/')))
                return NULL;
#endif
            *rslash = '\0';
            if (!find_unit_in_dir(real, uname, path, sizeof(path)))
                return NULL;
        }

        fp = fopen(path, "rb");
        if (!fp)
            return NULL;
        fseek(fp, 0, SEEK_END);
        fsz = ftell(fp);
        fseek(fp, 0, SEEK_SET);
        if (fsz <= 0 || fsz > 2 * 1024 * 1024)
        {
            fclose(fp);
            return NULL;
        }
        src = (char*)malloc((size_t)fsz + 1);
        if (!src)
        {
            fclose(fp);
            return NULL;
        }
        nread = fread(src, 1, (size_t)fsz, fp);
        fclose(fp);
        src[nread] = '\0';

        /* Scan skipping strings and comments to locate interface and implementation */
        for (i = 0; i < nread; )
        {
            char c = src[i];
            if (c == '\'')
            {
                i++;
                while (i < nread)
                {
                    if (src[i] == '\'')
                    {
                        i++;
                        if (i < nread && src[i] == '\'')
                            i++;
                        else
                            break;
                    }
                    else
                        i++;
                }
            }
            else if (c == '{')
            {
                i++;
                while (i < nread && src[i] != '}')
                    i++;
                if (i < nread)
                    i++;
            }
            else if (c == '(' && i + 1 < nread && src[i + 1] == '*')
            {
                i += 2;
                while (i + 1 < nread && !(src[i] == '*' && src[i + 1] == ')'))
                    i++;
                if (i + 1 < nread)
                    i += 2;
            }
            else if (c == '/' && i + 1 < nread && src[i + 1] == '/')
            {
                i += 2;
                while (i < nread && src[i] != '\n')
                    i++;
            }
            else if (isalpha((unsigned char)c) || c == '_')
            {
                size_t start = i;
                char word[64];
                size_t wlen;
                while (i < nread && (isalnum((unsigned char)src[i]) || src[i] == '_'))
                    i++;
                wlen = i - start;
                if (wlen < sizeof(word))
                {
                    size_t k;
                    for (k = 0; k < wlen; k++)
                        word[k] = (char)tolower((unsigned char)src[start + k]);
                    word[wlen] = '\0';
                    if (iface_end < 0 && strcmp(word, "interface") == 0)
                        iface_end = (long)i;
                    else if (iface_end >= 0 && strcmp(word, "implementation") == 0)
                    {
                        impl_start = (long)start;
                        break;
                    }
                }
            }
            else
                i++;
        }

        if (iface_end < 0 || impl_start < iface_end)
        {
            free(src);
            return NULL;
        }

        {
            static const char sentinel[] = "\nimplementation\n";
            size_t body_len = (size_t)(impl_start - iface_end);
            size_t total = body_len + sizeof(sentinel) - 1;
            char* slice = (char*)malloc(total + 1);
            if (!slice)
            {
                free(src);
                return NULL;
            }
            memcpy(slice, src + iface_end, body_len);
            memcpy(slice + body_len, sentinel, sizeof(sentinel));
            free(src);
            *out_len = (int)total;
            return slice;
        }
    }

    /* what: 1 = open the routine, 0 = close it, 2 = emit it empty */
    static void unit_proc(struct def* df, const char* prefix, struct idf* uid, int what)
    {
        if (err_occurred)
            return;
        if (what != 0)
            CodeBeginUnitProc(df, prefix, uid->id_text);
        if (what != 1)
            CodeEndUnitInit(df);
    }

    #define MAX_UNIT_QUEUE 32
    static char* seen_units[MAX_UNIT_QUEUE];
    static int n_seen_units = 0;
    static int in_unit_import = 0;
    static char* import_stack[MAX_UNIT_QUEUE];
    static int n_import_stack = 0;

    static void finish_unit_import(void)
    {
        if (n_import_stack > 0)
        {
            char* name = import_stack[--n_import_stack];
            RegisterImportedUnit(name);
            free(name);
        }
    }

    static int already_imported_unit(const char* name)
    {
        int i;
        for (i = 0; i < n_seen_units; i++)
            if (strcmp(seen_units[i], name) == 0)
                return 1;
        return 0;
    }

    static void queue_user_unit(const char* name, char** pending, int* npend)
    {
        if (is_builtin_unit(name) || already_imported_unit(name))
            return;
        if (*npend < MAX_UNIT_QUEUE)
            pending[(*npend)++] = strdup(name);
    }

    /* Names listed in a "uses" clause at the start of an interface
     * slice (Delphi "Name in 'file'" and dotted names accepted).
     */
    static int scan_slice_uses(const char* t, char** names, int max)
    {
        const char* p = t;
        int n = 0;

        for (;;)
        {
            while (*p && isspace((unsigned char)*p))
                p++;
            if (*p == '{')
            {
                while (*p && *p != '}')
                    p++;
                if (*p)
                    p++;
            }
            else if (p[0] == '(' && p[1] == '*')
            {
                p += 2;
                while (*p && !(p[0] == '*' && p[1] == ')'))
                    p++;
                if (*p)
                    p += 2;
            }
            else if (p[0] == '/' && p[1] == '/')
            {
                while (*p && *p != '\n')
                    p++;
            }
            else
                break;
        }
        if (strncasecmp(p, "uses", 4) != 0 || isalnum((unsigned char)p[4]) || p[4] == '_')
            return 0;
        p += 4;
        while (*p && *p != ';')
        {
            if (*p == '\'')
            {
                p++;
                while (*p && *p != '\'')
                    p++;
                if (*p)
                    p++;
            }
            else if (*p == '{')
            {
                while (*p && *p != '}')
                    p++;
                if (*p)
                    p++;
            }
            else if (isalpha((unsigned char)*p) || *p == '_')
            {
                char word[64];
                int len = 0;
                while (isalnum((unsigned char)*p) || *p == '_' || *p == '.')
                {
                    if (*p == '.')
                        len = 0; /* keep the last component */
                    else if (len < (int)sizeof(word) - 1)
                        word[len++] = (char)tolower((unsigned char)*p);
                    p++;
                }
                word[len] = '\0';
                if (strcmp(word, "in") != 0 && n < max)
                    names[n++] = strdup(word);
            }
            else
                p++;
        }
        return n;
    }

    /* Depth-first: a unit's interface dependencies come before it. */
    static void order_unit(const char* name, char** order_names, char** order_texts,
                           int* order_lens, int* norder)
    {
        char* deps[MAX_UNIT_QUEUE];
        int ndeps, i, slen = 0;
        char* text;

        if (is_builtin_unit(name) || already_imported_unit(name))
            return;
        text = load_unit_interface_text(name, &slen);
        if (!text)
            text = BuiltinUnitInterface(name, &slen);
        if (!text)
        {
            error("unit \"%s\" not found", name);
            return;
        }
        if (n_seen_units < MAX_UNIT_QUEUE)
            seen_units[n_seen_units++] = strdup(name);
        ndeps = scan_slice_uses(text, deps, MAX_UNIT_QUEUE);
        for (i = 0; i < ndeps; i++)
        {
            order_unit(deps[i], order_names, order_texts, order_lens, norder);
            free(deps[i]);
        }
        if (*norder < MAX_UNIT_QUEUE)
        {
            order_names[*norder] = strdup(name);
            order_texts[*norder] = text;
            order_lens[*norder] = slen;
            (*norder)++;
        }
        else
            free(text);
    }

    static void push_pending_units(char** pending, int npend)
    {
        char* names[MAX_UNIT_QUEUE];
        char* texts[MAX_UNIT_QUEUE];
        int lens[MAX_UNIT_QUEUE];
        int n = 0, i;

        for (i = 0; i < npend; i++)
        {
            order_unit(pending[i], names, texts, lens, &n);
            free(pending[i]);
        }
        /* Text insertion is a stack: push in reverse so names[0] is read
         * first.  A unit is registered for initialization when its
         * interface has been read (finish_unit_import), i.e. in this order.
         */
        for (i = n - 1; i >= 0; i--)
        {
            if (n_import_stack < MAX_UNIT_QUEUE)
                import_stack[n_import_stack++] = names[i];
            else
                free(names[i]);
            InsertText(texts[i], lens[i]);
            in_unit_import++;
            unit_kw_mode++;
        }
    }
}

%lexical LLlex;
%start LLparse, Program;

/* ISO section 6.10, p. 137 */
Program
    {
        struct def* df;
        arith dummy;
        struct def* parameters;
    }
    : ProgramHeading(&df)
        { parameters = GlobalScope->sc_def; }
    ';'
    UsesClause?
        {
            if (parameters)
            {
                if (!options['s'])
                {
                    /* Separately compiled units use these link names. Bind
                     * them before creating the stdin and stdout aliases. */
                    if (n_seen_units)
                    {
                        if (StdInputDef)
                            StdInputDef->var_name = "_pstdin";
                        if (StdOutputDef)
                            StdOutputDef->var_name = "_pstdout";
                    }
                    EnsureImplicitStdFiles();
                }
                make_extfl(parameters);
            }
        }
    Block(df)
        { stop_after_final_dot(); }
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
    %if (!options['s'] && dot.tk_symb == IDENT && strcmp(dot.TOK_IDF->id_text, "unit") == 0)
    UnitFile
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
                make_extfl(NULL);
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
            { stop_after_final_dot(); }
        [
            '.'
            | ';'
                {
                    if (options['s'])
                        error("'.' expected at end of program");
                }
        ]
            {
                if (!err_occurred)
                    CodeEndBlock(df, dummy);
                EndBlock(df);
                FreeNode(BlockScope->sc_lablist);
            }
    ]?
    ;

/* Turbo Pascal / FreePascal compilation unit:
 *   unit Name;
 *   interface [uses ...;] decls
 *   implementation [uses ...;] decls + bodies
 *   [initialization stmts [finalization stmts] | begin stmts]
 *   end.
 */
UnitFile
    {
        struct def* df;
        struct idf* uid;
        arith dummy;
    }
    : IDENT /* "unit" */
    IDENT
        {
            uid = dot.TOK_IDF;
            df = new_def();
            df->df_idf = uid;
            df->df_kind = D_MODULE;
            open_scope();
            GlobalScope = CurrentScope;
            df->prc_vis = CurrVis;
            EnterImplicitStdFiles();
            compiling_unit = 1;
            SetOwnUnitName(uid->id_text);
            unit_kw_mode++;
            if (n_seen_units < MAX_UNIT_QUEUE)
                seen_units[n_seen_units++] = strdup(uid->id_text);
        }
    ';'
    IDENT
        {
            if (strcmp(dot.TOK_IDF->id_text, "interface") != 0)
                error("\"interface\" expected in unit");
        }
    UsesClause?
    UnitInterfaceDecls(0)
        {
            /* everything in the interface is exported: never "unused" */
            struct def* d;
            for (d = CurrentScope->sc_def; d; d = d->df_nextinscope)
                d->df_flags |= D_USED;
        }
    IMPLEMENTATION
        { unit_private = 1; }
    UsesClause?
    Module(df, &dummy)
    [
        BEGIN
            { unit_proc(df, "_uinit_", uid, 1); }
        StatementSequence
        END
            {
                unit_proc(df, "_uinit_", uid, 0);
                unit_proc(df, "_ufini_", uid, 2);
            }
        |
        INITIALIZATION
            { unit_proc(df, "_uinit_", uid, 1); }
        StatementSequence
            { unit_proc(df, "_uinit_", uid, 0); }
        [
            FINALIZATION
                { unit_proc(df, "_ufini_", uid, 1); }
            StatementSequence
                { unit_proc(df, "_ufini_", uid, 0); }
            |
                { unit_proc(df, "_ufini_", uid, 2); }
        ]
        END
        |
        FINALIZATION
            {
                unit_proc(df, "_uinit_", uid, 2);
                unit_proc(df, "_ufini_", uid, 1);
            }
        StatementSequence
        END
            { unit_proc(df, "_ufini_", uid, 0); }
        |
        END
            {
                unit_proc(df, "_uinit_", uid, 2);
                unit_proc(df, "_ufini_", uid, 2);
            }
    ]
        {
            EndBlock(df);
            FreeNode(BlockScope->sc_lablist);
        }
        { stop_after_final_dot(); }
    '.'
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
        |
        /* Turbo Pascal extension: a heading without program
         * parameters implicitly provides input and output.
         */
            {
                if (!options['s'])
                {
                    EnterImplicitStdFiles();
                    make_extfl(NULL);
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

/* Turbo Pascal / FreePascal uses clause for built-in and user units.
 * Accepts dotted Delphi-style unit names such as System.SysUtils, and
 * imports interface declarations of user units found on disk.
 */
UsesClause
    {
        struct idf* last_id;
        char* pending[MAX_UNIT_QUEUE];
        int npend = 0;
        int base = in_unit_import;
        int real_uses = 0;
    }
    : IDENT
        {
            if (options['s'])
                error("uses clause is not standard Pascal");
            else if (strcmp(dot.TOK_IDF->id_text, "uses") != 0)
                error("\"%s\": unexpected identifier before block", dot.TOK_IDF->id_text);
            else
                real_uses = 1;
        }
    IDENT
        { last_id = dot.TOK_IDF; }
    [
        '.' IDENT
            { last_id = dot.TOK_IDF; }
    ]*
        {
            if (!options['s'] && real_uses && last_id)
                queue_user_unit(last_id->id_text, pending, &npend);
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
                if (!options['s'] && real_uses && last_id)
                    queue_user_unit(last_id->id_text, pending, &npend);
            }
    ]*
        {
            if (!options['s'] && npend > 0)
                push_pending_units(pending, npend);
        }
    ';'
    [
        %while (in_unit_import > base)
            { ImportingUnit++; }
        UsesClause?
        UnitInterfaceDecls(1)
        IMPLEMENTATION /* sentinel appended to the imported interface text */
            {
                ImportingUnit--;
                in_unit_import--;
                unit_kw_mode--;
                finish_unit_import();
                {
                    /* imported declarations need not be used */
                    struct def* d;
                    for (d = CurrentScope->sc_def; d; d = d->df_nextinscope)
                        d->df_flags |= D_USED;
                }
            }
    ]*
    ;
