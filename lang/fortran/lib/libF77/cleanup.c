/* The I/O library installs this callback only when it is initialized.
 * Arithmetic-only programs therefore do not link the unit table or I/O
 * finalizers, while STOP, signals, normal return and exit still close files. */
void (*f77_io_cleanup)(void);

void f77_cleanup(void)
{
    if (f77_io_cleanup) f77_io_cleanup();
}
