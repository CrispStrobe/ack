(* Turbo51: Ofs(T.field) is a field offset in a record type, a constant;
   BCD(b) packs 0..99 as two decimal digits; Byte(S) of a small set is its
   bits; Lo(W) := B and Hi(W) := B store one byte of a word *)
program o;
type
  T = record
    a: Word;
    b: array [1..4] of Byte;
    c: record x, y: Byte end;
  end;
  E = (e0, e1, e2, e3);
  ES = set of E;
var i: Integer; f: ES; w: Word; b: Byte;
begin
  writeln(Ofs(T.a), ' ', Ofs(T.b), ' ', Ofs(T.b[3]), ' ', Ofs(T.c.y));
  i := 59;
  writeln(BCD(i), ' ', BCD(7), ' ', BCD(99));
  f := [e0, e2];
  b := Byte(f);
  writeln(b, ' ', Byte(f + [e3]));
  w := $1234; b := $AB;
  Lo(w) := b;
  writeln(w);
  Hi(w) := $4D;
  writeln(w);
end.
