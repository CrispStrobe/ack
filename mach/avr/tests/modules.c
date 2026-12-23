/* Constant offsets into objects of another module, and long negation. */
struct record {
    char tag;
    int word;
    long wide;
    char last;
};

extern int words[];
extern char bytes[];
extern long longs[];
extern struct record record;
extern int word_at(int index);
extern int byte_at(int index);
extern long long_at(int index);

static long negate(long value)
{
    return -value;
}

int main(void)
{
    int *address;

    words[1] = 0x1234;
    words[127] = 0x2222;
    words[128] = 0x3333;
    words[190] = 0x4444;
    if (word_at(1) != 0x1234 || word_at(127) != 0x2222 ||
            word_at(128) != 0x3333 || word_at(190) != 0x4444)
        return 1;
    if (words[1] != 0x1234 || words[127] != 0x2222 ||
            words[128] != 0x3333 || words[190] != 0x4444)
        return 2;
    address = &words[190];
    if (*address != 0x4444 || address - words != 190)
        return 3;

    bytes[3] = 9;
    if (byte_at(3) != 9 || bytes[3] != 9 || bytes[4] != 5)
        return 4;

    if (longs[1] != 0x12345678L || longs[2] != -2L)
        return 5;
    longs[2] = 0x7654321L;
    if (long_at(2) != 0x7654321L || long_at(1) != 0x12345678L)
        return 6;

    longs[63] = 0x13572468L;
    if (long_at(63) != 0x13572468L || longs[63] != 0x13572468L)
        return 7;

    if (record.word != 0x2345 || record.wide != 0x00fedcbaL ||
            record.last != 'z')
        return 8;

    if (negate(0L) != 0L || negate(1L) != -1L || negate(-1L) != 1L)
        return 9;
    if (negate(0x100L) != -256L || negate(0x10000L) != -65536L ||
            negate(0x1000000L) != -16777216L)
        return 10;
    if (negate(0x12345678L) != -305419896L ||
            negate(-305419896L) != 0x12345678L)
        return 11;
    return 42;
}
