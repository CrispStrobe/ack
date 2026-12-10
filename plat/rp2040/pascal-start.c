/* Adapt the bare board's C entry convention to ACK Pascal's startup record. */
extern void _m_a_i_n(int, char **, char **);

int main(void)
{
	static char *empty[] = { 0 };
	_m_a_i_n(0, empty, empty);
	return 0;
}
