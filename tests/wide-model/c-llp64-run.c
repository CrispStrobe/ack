/* The EM test entry supplies a real initialized array in its high stack. */
#include <stddef.h>
#include <stdint.h>

#define CHECK(name, expr) typedef char check_##name[(expr) ? 1 : -1]
CHECK(long_width, sizeof(long) == 4);
CHECK(pointer_width, sizeof(void *) == 8);
CHECK(indexed_size_type, sizeof(sizeof(int)) == sizeof(size_t));
CHECK(integer_pointer_width, sizeof(intptr_t) == 8);

int *indexed(int *base, long index)
{
    return (int *)(intptr_t)(base + index);
}
