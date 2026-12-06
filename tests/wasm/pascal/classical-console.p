program probe(output);
var values: array[1..3] of integer;

procedure fill(base: integer);
  procedure item(i: integer);
  begin
    values[i] := base * i
  end;
begin
  item(1); item(2); item(3)
end;

begin
  fill(7);
  writeln(values[1] + values[2] + values[3]:1)
end.
