typedef char check_word[sizeof(int) == 4 ? 1 : -1];
typedef char check_pointer[sizeof(void *) == W1_POINTER_BYTES ? 1 : -1];

const char *w1_message(void);
int w1_write(const char *, int);

int main(void)
{
    return w1_write(w1_message(), 12);
}
