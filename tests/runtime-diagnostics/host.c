/* Exercise the actual diagnostic implementations with captured OS writes.
 * Compile with RUNTIME=1 (Pascal), 2 (Modula-2), or 3 (BASIC), and an explicit
 * ACKCONF_WANT_RUNTIME_ERROR_TEXT value. Native target execution is separate. */
#include <limits.h>
#include <setjmp.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static char output[8192];
static size_t used;
static int status, cleaned, installed, expected_fd, failed, checks;
static jmp_buf stopped;
int test_line;
char* test_file;
static char* arguments[] = { "program", NULL };

static ssize_t capture_write(int fd, const void* bytes, size_t count)
{
    if (fd != expected_fd || count > sizeof(output) - used - 1)
        abort();
    memcpy(output + used, bytes, count);
    used += count;
    output[used] = 0;
    return count;
}
static void capture_exit(int value)
{
    status = value;
    longjmp(stopped, 1);
}
static void reset(void)
{
    used = 0;
    output[0] = 0;
    status = 9876;
    cleaned = installed = 0;
    test_line = 0;
    test_file = NULL;
}
static void check(const char* name, const char* expected, int exit_status)
{
    checks++;
    if (strcmp(output, expected) || status != exit_status)
    {
        fprintf(stderr, "%s: got [%s] status %d, expected [%s] status %d\n",
                name, output, status, expected, exit_status);
        failed++;
    }
}

#define write capture_write
#define _exit capture_exit
#define exit capture_exit

#if RUNTIME == 1
struct file { unsigned flags; char* fname; };
char** _pargv = arguments;
struct file* _curfil;
#include "pc-diagnostic.c"
static void run(unsigned number)
{
    if (!setjmp(stopped))
        _catch(number);
}
int main(void)
{
    char expected[8192], name[2049];
    struct file file;
    expected_fd = 2;
    if (!ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT)
    {
        reset(); test_file=(char*)1; test_line=INT_MIN; run(123);
        check("unavailable source metadata",": error number 123\n",124);
        return failed != 0;
    }
    reset(); run(123); check("unknown", "program: error number 123\n", 124);
    reset(); test_line=42; test_file="source.p"; run(EIDIVZ);
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
    check("source", "source.p, 42: divide by 0\n", EIDIVZ+1);
#else
    check("source", "source.p, 42: error number 6\n", EIDIVZ+1);
#endif
    reset(); file.flags=MAGIC; file.fname="OUTPUT"; _curfil=&file; run(EWRITEF);
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
    check("file", "program: file OUTPUT: not writable\n", EWRITEF+1);
#else
    check("file", "program: file OUTPUT: error number 96\n", EWRITEF+1);
#endif
    _curfil=NULL;
    reset(); run((unsigned)INT_MIN);
    snprintf(expected,sizeof(expected),"program: error number %d\n",INT_MIN);
    check("signed minimum",expected,INT_MIN+1);
    reset(); run(UINT_MAX); check("negative one","program: error number -1\n",0);
    reset(); test_line=-1; run(123);
    snprintf(expected,sizeof(expected),"program, %u: error number 123\n",UINT_MAX);
    check("unsigned line",expected,124);
    memset(name,'x',sizeof(name)-1); name[sizeof(name)-1]=0;
    reset(); test_file=name; run(123);
    snprintf(expected,sizeof(expected),"%s: error number 123\n",name);
    check("long filename",expected,124);
    reset(); _pargv=NULL; run(123); check("no context",": error number 123\n",124);
    printf("Pascal diagnostics: %d checks, %d failures\n",checks,failed);
    return failed != 0;
}
#elif RUNTIME == 2
char** argv = arguments;
int argc = 1;
int __signo;
void _cleanup(void) { cleaned++; }
/* catch() re-installs itself by assigning handler (as SIG would). */
void (*handler)(int);
int LINO(void) { return test_line; }
char* FILN(void) { return test_file; }
void _Traps__Message(char* str, int low, unsigned high, int size)
{
    char prefix[4096];
    (void)low; (void)high; (void)size;
    if (test_file)
        snprintf(prefix,sizeof(prefix),"\"%s\"",test_file);
    else
        snprintf(prefix,sizeof(prefix),"%s",argc ? argv[0] : "");
    capture_write(2,prefix,strlen(prefix));
    if (test_line)
    {
        snprintf(prefix,sizeof(prefix),", line %d",test_line);
        capture_write(2,prefix,strlen(prefix));
    }
    capture_write(2,": ",2);
    capture_write(2,str,strlen(str));
    capture_write(2,"\n",1);
}
#include "m2-diagnostic.c"
static void run(int number)
{
    handler = NULL;
    if (!setjmp(stopped))
        catch(number);
    if (handler == catch) installed++;
}
int main(void)
{
    char expected[256];
    expected_fd=2;
    if (!ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT)
    {
        reset(); test_file=(char*)1; test_line=INT_MIN; run(123);
        check("unavailable source metadata",": error number 123\n",124);
        return failed != 0;
    }
    reset(); run(123); check("unknown","program: error number 123\n",124);
    reset(); test_line=42; test_file="source.mod"; run(EIDIVZ);
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
    check("source","\"source.mod\", line 42: divide by 0\n",EIDIVZ+1);
#else
    check("source","\"source.mod\", line 42: error number 6\n",EIDIVZ+1);
#endif
    if (cleaned!=1 || installed!=0) failed++;
    reset(); run(M2_FORCH);
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
    check("warning","program: (warning) FOR-loop control variable was changed in the body\n",9876);
#else
    check("warning","program: error number 68\n",9876);
#endif
    if (cleaned!=0 || installed!=1) failed++;
#if !ACKCONF_WANT_RUNTIME_ERROR_TEXT
    reset(); test_line=INT_MIN; run(INT_MIN);
    snprintf(expected,sizeof(expected),"program, line %d: error number %d\n",INT_MIN,INT_MIN);
    check("signed minima",expected,INT_MIN+1);
    reset(); argc=0; argv=NULL; run(123); check("no context",": error number 123\n",124);
#endif
    printf("Modula-2 diagnostics: %d checks, %d failures\n",checks,failed);
    return failed != 0;
}
#elif RUNTIME == 3
static int (*monitor_handler)(int);
static int monitor_installs;
void _setsig(int (*handler)(int)) { monitor_handler=handler; monitor_installs++; }
static int capture_printf(const char* format, ...)
{
    char text[1024];
    int count;
    va_list arguments;
    va_start(arguments, format);
    count = vsnprintf(text, sizeof(text), format, arguments);
    va_end(arguments);
    if (count < 0 || count >= sizeof(text)) abort();
    capture_write(1, text, count);
    return count;
}
#define printf capture_printf
void _setline(void) { }
#include "basic-diagnostic.c"
#include "basic-trap.c"
#include "basic-trpset.c"
#undef printf
static void run(int number, int fatal)
{
    if (!setjmp(stopped))
    {
        if (fatal) _trpfatal(number);
        else error(number);
    }
}
int main(void)
{
    char expected[256];
    expected_fd=1;
    reset(); _erlsym=42; run(27,0);
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
    check("error","LINE 42:ERROR 27: Bad file number\n",-1);
#else
    check("error","LINE 42:ERROR 27\n",-1);
#endif
    if (_errsym!=27) failed++;
    reset(); _erlsym=0; run(11,1);
    check("fatal","LINE 0: FATAL ERROR: trap 11\n",-1);
    if (_errsym!=11) failed++;
#if !ACKCONF_WANT_RUNTIME_ERROR_TEXT
    reset(); _erlsym=INT_MIN; run(INT_MIN,0);
    snprintf(expected,sizeof(expected),"LINE %d:ERROR %d\n",INT_MIN,INT_MIN);
    check("signed minima",expected,-1);
#endif
#if ACKCONF_BASIC_EM_TRAPS
    {
        static const int traps[]={4,5,7,9,16,17,21,22,25};
        int signals[]={SIGFPE,SIGFPE,SIGFPE,SIGFPE,SIGSEGV,SIGSEGV,SIGSEGV,SIGBUS,SIGSYS};
        size_t i;
        _ini_trp(); _ini_trp();
        if (monitor_installs!=1 || !monitor_handler) failed++;
        for (i=0;i<sizeof(traps)/sizeof(traps[0]);i++)
        {
            reset(); _erlsym=0; _trpline=0;
            if (!setjmp(stopped)) monitor_handler(traps[i]);
            snprintf(expected,sizeof(expected),"LINE 0: FATAL ERROR: trap %d\n",signals[i]);
            check("monitor trap mapping",expected,-1);
        }
        reset();
        if (monitor_handler(0)!=0 || monitor_handler(128)!=0 || used) failed++;
        _trpset(17); /* ON ERROR GOTO 17: also installs the jump */
        i=setjmp(trpbuf);
        if (!i) monitor_handler(4);
        if (i!=17 || _trpline!=0 || _errsym!=SIGFPE || monitor_installs!=1 || used) failed++;
    }
#endif
    printf("BASIC diagnostics: %d checks, %d failures\n",checks,failed);
    return failed != 0;
}
#endif
