typedef char check_model[(sizeof(int) == 4 && sizeof(void *) == 8) ? 1 : -1];

int w5_target = 73;
int *volatile w5_slot = &w5_target;

int *w5_relay(int *p)
{
    return p;
}

int w5_probe(void)
{
    return *w5_relay(w5_slot);
}
