program gmp_test;
{ Wave 13: the built-in gmp unit (mpz_* subset, mp_printf) and text
  after the final "end." being ignored, as in FPC. }
uses gmp;
var a, b, c, q, r, m: mpz_t; s: string; i: longint;
begin
  mpz_init_set_ui(a, 1);
  for i := 2 to 30 do mpz_mul_ui(a, a, i);
  writeln(mpz_get_str(nil, 10, a));
  mpz_init_set_str(b, '-123456789012345678901234567890', 10);
  mpz_init(c); mpz_add(c, a, b); writeln(mpz_get_str(nil, 10, c));
  mpz_sub(c, b, a); writeln(mpz_get_str(nil, 10, c));
  mpz_mul(c, a, b); writeln(mpz_get_str(nil, 10, c));
  mpz_init(q); mpz_init(r);
  mpz_tdiv_qr(q, r, a, b); writeln(mpz_get_str(nil, 10, q), ' ', mpz_get_str(nil, 10, r));
  mpz_fdiv_qr(q, r, a, b); writeln(mpz_get_str(nil, 10, q), ' ', mpz_get_str(nil, 10, r));
  mpz_ui_pow_ui(c, 2, 100);
  writeln(mpz_get_str(nil, 10, c), ' ', mpz_get_str(nil, 16, c), ' ', mpz_sizeinbase(c, 2));
  mpz_init(m); mpz_ui_pow_ui(m, 10, 12);
  mpz_powm_ui(r, c, 12345, m); writeln(mpz_get_str(nil, 10, r));
  mpz_sqrt(r, a); writeln(mpz_get_str(nil, 10, r));
  mpz_set_ui(c, 1000003);
  writeln(mpz_probab_prime_p(c, 25), mpz_probab_prime_p(a, 25), mpz_cmp(a, b), mpz_cmp_ui(m, 5));
  mpz_set_ui(m, 1000); mpz_nextprime(r, m); writeln(mpz_get_str(nil, 10, r));
  s := mpz_get_str(nil, 10, a); writeln(s, ' ', length(s));
  mp_printf('%Zd items' + chr(10), @a);
  mpz_set_si(c, -7); writeln(mpz_fdiv_ui(c, 3), ' ', mpz_tdiv_q_ui(q, c, 2), ' ', mpz_get_si(q));
  mpz_gcd(r, a, m); writeln(mpz_get_str(nil, 10, r));
  mpz_clear(a)
end.

Output: anything after the final "end." is ignored, like FPC does.
 * stray + symbols ! #
