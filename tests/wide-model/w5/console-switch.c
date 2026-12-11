static int dense(int n)
{
    switch (n) {
    case -2: return 31;
    case -1: return 12;
    case 0: return 44;
    case 2: return 72;
    default: return 93;
    }
}

static int sparse(int n)
{
    switch (n) {
    case -300000: return 17;
    case -2: return 27;
    case 200000: return 39;
    default: return 54;
    }
}

static volatile int selector;

int main(void)
{
    selector = -2;
    if (dense(selector) != 31 || sparse(selector) != 27)
        return 1;
    selector = 1;
    if (dense(selector) != 93 || sparse(selector) != 54)
        return 2;
    selector = 2;
    if (dense(selector) != 72)
        return 3;
    selector = 200000;
    if (sparse(selector) != 39)
        return 4;
    selector = -300000;
    if (sparse(selector) != 17)
        return 5;
    return 0;
}
