/* ACK Pascal integer and var integer on EM44 and Linux/i386. */
typedef char require_four_byte_int_and_pointer[
    sizeof(int) == 4 && sizeof(int *) == 4 ? 1 : -1];

extern int adjust(int *value, int delta);

int applyvec(int version, int count, int *data, int delta)
{
    int i, status;

    if (version != 1)
        return -1;
    if (count != 3)
        return -2;
    if ((unsigned int)data % 4 != 0)
        return -4;
    for (i = 0; i < count; ++i) {
        status = adjust(&data[i], delta);
        if (status != 0)
            return status;
    }
    return count;
}
