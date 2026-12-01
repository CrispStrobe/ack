extern double _sqt(double);

double SQRT(int *staticlink, double x)
{
    (void)staticlink;
    return _sqt(x);
}
