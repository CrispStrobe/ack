typedef char wide_model[sizeof(int) == 4 && sizeof(char *) == 8 ? 1 : -1];

int main(int argc, char **argv)
{
    /* This fixture is invoked with at least one supplied argument. */
    return argc + (unsigned char)*argv[1];
}