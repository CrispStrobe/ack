program p(output);
type k=(ki,kc); v=record case tag:k of ki:(i:integer); kc:(c:char) end;
var r:v;
begin r.tag:=ki; r.i:=42; writeln(r.i); r.tag:=kc; r.c:='z'; writeln(r.c)
end.
