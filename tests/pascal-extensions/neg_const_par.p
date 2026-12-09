program negconstpar(output);

procedure bad(const x: integer);
begin
    x := 1;
    inc(x)
end;

begin
    bad(0)
end.
