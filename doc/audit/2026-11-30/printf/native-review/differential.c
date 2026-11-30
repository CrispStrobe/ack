#include <ctype.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

typedef va_list *ack_native_va_list;
#define va_list ack_native_va_list
#undef va_arg
#define va_arg(a, t) __builtin_va_arg(*(a), t)
#define _vfprintf ack_probe_vfprintf
#define _EM_WSIZE 4
#define _EM_LSIZE 8
#define _EM_PSIZE 8
#define _EM_LLSIZE 8
#define ACKCONF_WANT_STDIO 1
#define ACKCONF_WANT_STDIO_FLOAT 0
char* _i_compute(unsigned long, int, char*, int);
#include "doprnt.c"
#include "icompute.c"
#undef _vfprintf
#undef va_list
#undef va_arg
#define va_arg(a, t) __builtin_va_arg(a, t)

static char output[8192];
static int length, fail_at=-1, calls;
static int capture(int c) {
    calls++;
    if (length == fail_at || length >= (int)sizeof(output)-1) return -1;
    output[length++] = c;
    return 0;
}
static int ack_format(const char *fmt, ...) {
    va_list ap;
    int result;
    length=0;
    calls=0;
    _doprnt_put=capture;
    va_start(ap, fmt);
    result=ack_probe_vfprintf(fmt, &ap);
    va_end(ap);
    output[length]=0;
    return result;
}
static int failures, checks;
static void compare(const char *fmt, int precision, int width, int ar, int hr,
                    int an, int hn, const char *host) {
    checks++;
    if(ar!=hr || an!=hn || strcmp(output,host)) {
        if(failures++<15)
            fprintf(stderr,"Mismatch fmt=%s precision=%d width=%d returns=%d/%d counts=%d/%d lens=%u/%u\n",
                    fmt,precision,width,ar,hr,an,hn,(unsigned)strlen(output),(unsigned)strlen(host));
    }
}
#define RUN_VALUE(value) do { \
    int an=-1,hn=-1; \
    int ar=ack_format(fmt,w,p,value,&an,23); \
    int hr=snprintf(host,sizeof(host),fmt,w,p,value,&hn,23); \
    compare(fmt,p,w,ar,hr,an,hn,host); \
} while(0)
int main(void) {
    static const char* lengths[]={"","h","l","ll"};
    static const char* signed_flags[]={"","-","0","+"," ","+0","-0","+ ","-+0"};
    static const char* unsigned_flags[]={"","-","0","-0","#","#0","-#","-#0"};
    static int widths[]={-300,-130,-5,0,5,20,128,129,300};
    static int precisions[]={-1,0,1,2,5,20,127,128,129,256,512,4096};
    static const char conversions[]="diuoxX";
    char fmt[80],host[8192];
    unsigned ci,fi,li,wi,pi;
    for(ci=0;ci<sizeof(conversions)-1;ci++) {
        int signed_=(conversions[ci]=='d'||conversions[ci]=='i');
        unsigned flag_count=signed_?sizeof(signed_flags)/sizeof(signed_flags[0]):sizeof(unsigned_flags)/sizeof(unsigned_flags[0]);
        for(fi=0;fi<flag_count;fi++) {
            const char* flags=signed_?signed_flags[fi]:unsigned_flags[fi];
            if(conversions[ci]=='u' && strchr(flags,'#')) continue;
            for(li=0;li<4;li++) {
                sprintf(fmt,"[%%%s*.*%s%c]%%n:%%d",flags,lengths[li],conversions[ci]);
                for(wi=0;wi<sizeof(widths)/sizeof(widths[0]);wi++)
                for(pi=0;pi<sizeof(precisions)/sizeof(precisions[0]);pi++) {
                    int w=widths[wi],p=precisions[pi];
                    if(signed_) {
                        if(li==0) {RUN_VALUE(0);RUN_VALUE(-1);RUN_VALUE(INT_MIN);RUN_VALUE(INT_MAX);}
                        if(li==1) {RUN_VALUE(0);RUN_VALUE(-1);RUN_VALUE((int)SHRT_MIN);RUN_VALUE((int)SHRT_MAX);}
                        if(li==2) {RUN_VALUE(0L);RUN_VALUE(-1L);RUN_VALUE(LONG_MIN);RUN_VALUE(LONG_MAX);}
                        if(li==3) {RUN_VALUE(0LL);RUN_VALUE(-1LL);RUN_VALUE(LLONG_MIN);RUN_VALUE(LLONG_MAX);}
                    } else {
                        if(li==0) {RUN_VALUE(0U);RUN_VALUE(1U);RUN_VALUE(UINT_MAX);}
                        if(li==1) {RUN_VALUE(0U);RUN_VALUE(1U);RUN_VALUE((unsigned)USHRT_MAX);}
                        if(li==2) {RUN_VALUE(0UL);RUN_VALUE(1UL);RUN_VALUE(ULONG_MAX);}
                        if(li==3) {RUN_VALUE(0ULL);RUN_VALUE(1ULL);RUN_VALUE(ULLONG_MAX);}
                    }
                }
            }
        }
    }
    /* Known finite output; every callback cut must stop immediately. */
    for(fail_at=0;fail_at<144;fail_at++) {
        int n=-1;
        int r=ack_format("%+140.129ld:%n%d",-123L,&n,7);
        checks++;
        if(fail_at<142) {
            if(r!=-1 || calls!=fail_at+1 || length!=fail_at || (fail_at<141&&n!=-1)) failures++;
        } else if(r!=142 || calls!=142 || length!=142 || n!=141) failures++;
    }
    printf("Independent formatter differential: %d checks, %d failures\n",checks,failures);
    return failures?1:0;
}
