typedef char check_word[sizeof(int) == 4 ? 1 : -1];
typedef char check_pointer[sizeof(void *) == W1_POINTER_BYTES ? 1 : -1];

const char w1_bytes[] = "xxhello EM44W\n";
const char *w1_slot = w1_bytes + 1;

const char *w1_message(void)
{
    return w1_slot + 1;
}
