#include <errno.h>
#include <limits.h>
#include <locale.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    static char key[5] = "xxxx";
    struct lconv *info;
    if (!setlocale(LC_ALL, "C") || strcmp(setlocale(LC_ALL, NULL), "C") ||
        !setlocale(LC_NUMERIC, "") || setlocale(LC_ALL, "invalid-locale") ||
        setlocale(-1, "C") || setlocale(-1, NULL))
        return 20;
    info = localeconv();
    if (strcmp(info->decimal_point, ".") || info->thousands_sep[0] ||
        info->frac_digits != CHAR_MAX || info->int_n_sign_posn != CHAR_MAX)
        return 21;
    if (strcoll("\200", "z") <= 0 || strcoll("abc", "abc") || strcoll("abc", "abd") >= 0)
        return 22;
    if (strxfrm(NULL, "abc", 0) != 3 || strxfrm(key, "abc", 3) != 3 || key[3] != 'x' ||
        strxfrm(key, "abc", sizeof(key)) != 3 || strcmp(key, "abc"))
        return 23;
    if (strcmp(strerror(-1), "unknown error") || strcmp(strerror(ERANGE), "Result too large"))
        return 24;
    errno = EINVAL;
    perror("probe");
    return 0;
}
