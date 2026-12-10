program oop_newinit;
{ Wave 13: New(p, Init(...)) / Dispose(p, Done) for Turbo Pascal objects,
  and short-circuit and/or ($B-) as in Turbo Pascal and FPC }
type
  PCounter = ^TCounter;
  TCounter = object
    n: integer;
    constructor Init(start: integer);
    destructor Done;
    procedure Bump; virtual;
  end;
  PNode = ^TNode;
  TNode = record k: integer; next: PNode end;

constructor TCounter.Init(start: integer);
begin
  n := start;
  writeln('init ', n)
end;

destructor TCounter.Done;
begin
  writeln('done ', n)
end;

procedure TCounter.Bump;
begin
  n := n + 1
end;

var c: PCounter; p: PNode; calls: integer;

function touch(b: boolean): boolean;
begin
  calls := calls + 1;
  touch := b
end;

begin
  New(c, Init(41));
  c^.Bump;
  Dispose(c, Done);
  p := nil;
  if (p <> nil) and (p^.k = 0) then writeln('wrong') else writeln('nil guarded');
  if (p = nil) or (p^.k = 0) then writeln('or guarded');
  calls := 0;
  if touch(false) and touch(true) then;
  if touch(true) or touch(false) then;
  if touch(true) and touch(false) then;
  writeln('calls ', calls)
end.
