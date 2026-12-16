program ownership(output);
procedure left;
  procedure inspect;
  var x: integer;
  begin
    x := 11;
    {$I 'print.p.inc'}
  end;
begin
  inspect
end;
procedure right;
  procedure inspect;
  var other, x: integer;
  begin
    other := 17;
    x := 22;
    {$I 'print.p.inc'}
    writeln(other:1)
  end;
begin
  inspect
end;
begin
  left;
  right
end.
