#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

/* Test the actual header types, not just equality of size. */
#if _EM_LSIZE == 8
extern void size_model(unsigned long);
extern void pointer_model(unsigned long);
#elif _EM_LSIZE == 4 && _EM_LLSIZE == 8
extern void size_model(unsigned long long);
extern void pointer_model(unsigned long long);
#else
#error expected LP64 or LLP64
#endif
extern void size_model(size_t);
extern void pointer_model(uintptr_t);
typedef char wide_types[sizeof(size_t) == 8 && sizeof(void*) == 8 ? 1 : -1];

int main(void)
{
    int size_count, pointer_count;
    size_t size = ((size_t)0xf1234567UL << 32) | 0x89abcdefUL;
    uintptr_t bits = ((uintptr_t)0x81234567UL << 32) | 0x2468ace0UL;

    /* The int before the wide argument makes its packed EM slot unaligned.
     * The int after it detects a wrong va_arg cursor. Never dereference bits. */
    size_count = printf("%d|%zu|%d\n", -17, size, 51);
    pointer_count = printf("%d|%p|%d\n", 23, (void*)bits, -72);
    return (size_count != 28) + 2 * (pointer_count != 26);
}
