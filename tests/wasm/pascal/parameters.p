program parameters(output);
var counter: integer;
procedure top(number: integer; letter: char; ready: boolean; var destination: integer);
  procedure inner(number: integer; letter: char; ready: boolean; var destination: integer);
  begin
    if ready then destination := destination + number + ord(letter);
    writeln(destination:1)
  end;
begin
  if ready then destination := destination + number + ord(letter);
  inner(-9, chr(233), true, destination)
end;
begin
  counter := 41;
  top(-7, 'A', true, counter);
  writeln(counter:1)
end.
