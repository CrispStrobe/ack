program implicit_files;
{ Turbo Pascal: a heading without parameters provides input and output }
var c: char; n: integer;
begin
  n := 0;
  while not eof do
  begin
    while not eoln do begin read(c); n := n + 1 end;
    readln
  end;
  writeln('chars=', n:1);
  write(output, 'done');
  writeln
end.
