typedef char check_model[(sizeof(int) == 4 && sizeof(char **) == 8) ? 1 : -1];

/* The Darwin shim supplies the real process vectors, not fixture arrays. */
int w5_probe(int argc, char **argv, char **envp)
{
    if (argc != 2 || argv[1][0] != 'P' || argv[argc] != 0)
        return 94;
    if (!envp[0])
        return 23;
    if (envp[1] || envp[0][0] != 'X' || envp[0][1] != '=')
        return 95;
    return (unsigned char)envp[0][2];
}
