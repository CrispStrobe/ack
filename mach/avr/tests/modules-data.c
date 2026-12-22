/* Data for modules.c.  bytes comes first, so longs starts past a page
 * boundary and longs[63], 252 bytes in, needs a carry into the high byte. */
struct record {
    char tag;
    int word;
    long wide;
    char last;
};

int words[200];
char bytes[5] = { 1, 2, 3, 4, 5 };
long longs[70] = { 10L, 0x12345678L, -2L };
struct record record = { 'r', 0x2345, 0x00fedcbaL, 'z' };

int word_at(int index)
{
    return words[index];
}

int byte_at(int index)
{
    return bytes[index];
}

long long_at(int index)
{
    return longs[index];
}
