program negstrictext2(output);
const
    tc: integer = 1;
var
    d: double;
    a: integer;

procedure p(const x: integer);
begin
end;

procedure q();
begin
end;

begin
    a := 1 and 3;
    p(a);
    q()
    // line comment not allowed under -s
end.
