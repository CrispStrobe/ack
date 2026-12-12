typedef char check_model[(sizeof(int) == 4 && sizeof(char **) == 8) ? 1 : -1];

/* The native entry checks the live argv address and packs argc and argv. */
int w5_probe(int argc, char **argv)
{
    return argc + (unsigned char)argv[argc - 1][0];
}
