unit Drivers;

interface

procedure RunDriver;

implementation

var
  Port: Text;

procedure Send(c: Integer);
begin
  TI := False;
  SBUF := c;
  while not TI do
    ;
end;

procedure Upper(c: Integer);
begin
  if (c >= Ord('a')) and (c <= Ord('z')) then
    c := c - 32;
  Send(c)
end;

procedure First(c: Integer);
begin
  if c = Ord(Port^) then
    Send(c)
  else
    Send(Ord('!'));
  Assign(Port, Upper)
end;

procedure RunDriver;
begin
  SCON := $50;
  TI := True;
  Assign(Port, First);
  Write(Port, 'abc');
  Writeln(Port, 'def')
end;

end.
