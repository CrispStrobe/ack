program pchar;
{ Wave 13: implicit PChar <-> string conversions, length(PChar) }
var p, q: pchar; s: string; c: char;
procedure show(x: pchar); begin writeln('show:', x, ' ', length(x)) end;
function mk: string; begin mk := p end;
begin
  p := 'hello';
  s := p;
  writeln(s, ' ', length(p), ' ', p[1], ' ', p);
  q := 'abc' + chr(65);
  writeln(q, length(q));
  s := 'from string'; q := s; s := 'changed'; writeln(q);
  c := 'z'; q := c; writeln(q);
  show('literal'); show(s); show(p);
  writeln(mk);
  p := nil; writeln(length(p), p = nil)
end.
