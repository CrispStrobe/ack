unit CNames;
{ Routines with the names of C routines that the runtime calls itself. }
interface
function getenv(n: integer): integer;
function strlen(n: integer): integer;
procedure malloc(var n: integer);
implementation
function strlen(n: integer): integer;
begin
  strlen := n + 1
end;
function getenv(n: integer): integer;
begin
  getenv := strlen(n) * 2
end;
procedure malloc(var n: integer);
begin
  n := getenv(n)
end;
end.
