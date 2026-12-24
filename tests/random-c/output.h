/* Output of the random programs, without the C library, so that the
 * reference needs neither 32-bit headers nor a 32-bit libc. */

static void hex(unsigned long v);
static void end(void);

#if defined(__AVR__) || defined(RANDOM_AVR)

/* avr-run.mjs watches two registers that the ATmega328P does not have. */
static void hex(unsigned long v)
{
    int i;

    for (i = 0; i < 4; i++)
    {
        *(volatile unsigned char *)0xBD = (unsigned char)v;
        v >>= 8;
    }
}

static void end(void)
{
    *(volatile unsigned char *)0xBA = 1;
    for (;;)
        ;
}

#else

#ifdef RANDOM_SMALL
#define SIZE 540    /* for boards with little RAM: written when it is full */
static void flush(void);
#else
#define SIZE 60000
#endif
static char text[SIZE];
static int length;

static void hex(unsigned long v)
{
    int i;

    if (length + 9 > SIZE)
#ifdef RANDOM_SMALL
        flush();
#else
        return;
#endif
    for (i = 28; i >= 0; i -= 4)
        text[length++] = "0123456789abcdef"[(v >> i) & 15];
    text[length++] = '\n';
}

#if defined(REFERENCE) && !defined(__i386__)

extern long write(int, const void *, unsigned long);
extern void _exit(int);

static void end(void)
{
    if (write(1, text, length) != length)
        _exit(1);
    _exit(0);
}

#elif defined(REFERENCE)

static int syscall3(int number, int a, const void *b, int c)
{
    int result;

    __asm__ volatile("int $0x80" : "=a"(result)
        : "a"(number), "b"(a), "c"(b), "d"(c) : "memory");
    return result;
}

void *memset(void *p, int c, unsigned n)
{
    volatile char *q = p;

    while (n--)
        *q++ = c;
    return p;
}

void *memcpy(void *p, const void *s, unsigned n)
{
    volatile char *q = p;
    const char *t = s;

    while (n--)
        *q++ = *t++;
    return p;
}

static void end(void)
{
    syscall3(4, 1, text, length);
    for (;;)
        syscall3(1, 0, 0, 0);
}

int main(void);
__asm__(".globl _start\n_start: and $-16, %esp\n call main\n");

#else

int write(int fd, const char *p, unsigned n);
void exit(int status);

/* In parts, as em22 and pipes may take less than everything at once. */
static void flush(void)
{
    int done = 0;

    while (done < length)
    {
        int n = write(1, text + done, length - done > 512 ? 512 : length - done);

        if (n <= 0)
            exit(1);
        done += n;
    }
    length = 0;
}

static void end(void)
{
    flush();
    exit(0);
}

#endif
#endif
