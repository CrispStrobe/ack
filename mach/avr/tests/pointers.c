/* Two bytes of an int are read through an address in Z.  Reading the first one
 * through another register must not lose Z.  Returns 42. */

struct object
{
    int first;
    int array[4];
    long last;
};

int through_volatile(volatile struct object* p)
{
    int a = p->first;
    int b = p->array[2];

    return a - b + p->array[0];
}

int through_plain(struct object* p, int* q)
{
    int a = p->first;
    int b = (&p->array[1])[1];
    struct object copy;

    copy = *p;
    *q = copy.first;
    return a + b + (int)copy.last;
}

void store(volatile struct object* p, int value)
{
    p->first = value;
    p->array[2] = value + 1;
    p->array[1] = p->array[2] + p->first;
}

int main(void)
{
    struct object object;
    int out = 0;

    object.first = 0x1234;
    object.array[0] = 0x0102;
    object.array[1] = 0x5566;
    object.array[2] = 0x7788;
    object.array[3] = (int)0x99aa;
    object.last = 0x00010003L;
    if (through_volatile(&object) != 0x1234 - 0x7788 + 0x0102)
        return 1;
    if (through_plain(&object, &out) != (int)(0x1234u + 0x7788u + 3u))
        return 2;
    if (out != 0x1234)
        return 3;
    store(&object, 0x0203);
    if (object.first != 0x0203 || object.array[2] != 0x0204
        || object.array[1] != 0x0407 || object.array[3] != (int)0x99aa)
        return 4;
    return 42;
}
