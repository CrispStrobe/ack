program label_order(output);
{ Wave 13: a label section after the routines (FPC allows declaration
  sections in any order) gets EM labels that do not clash with the
  main program's own }
procedure p;
label 7;
begin
  goto 7;
  writeln('skipped');
7:
  writeln('in p')
end;

label 1, 2;
var i: integer;

procedure q;
begin
  writeln('in q');
  goto 2
end;

begin
  i := 0;
1:
  i := i + 1;
  if i < 3 then goto 1;
  writeln('loop ', i);
  p;
  q;
  writeln('not reached');
2:
  writeln('done')
end.
