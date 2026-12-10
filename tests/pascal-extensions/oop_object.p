program oop_object;
{ Wave 13: Turbo Pascal objects: fields, methods, self, inheritance,
  constructors, virtual methods through a pointer, inherited, with }
type
  TShape = object
    name: string;
    x, y: integer;
    constructor Init(const n: string; ax, ay: integer);
    function Area: integer; virtual;
    procedure Show;
    procedure Move(dx, dy: integer);
  end;
  PShape = ^TShape;
  TRect = object(TShape)
    w, h: integer;
    constructor Init(const n: string; ax, ay, aw, ah: integer);
    function Area: integer; virtual;
  end;
  PRect = ^TRect;

constructor TShape.Init(const n: string; ax, ay: integer);
begin
  name := n; x := ax; y := ay
end;

function TShape.Area: integer;
begin
  Area := 0
end;

procedure TShape.Show;
begin
  writeln(name, ' at ', x, ',', y, ' area ', Area)
end;

procedure TShape.Move(dx, dy: integer);
begin
  x := x + dx;
  self.y := self.y + dy
end;

constructor TRect.Init(const n: string; ax, ay, aw, ah: integer);
begin
  inherited Init(n, ax, ay);
  w := aw; h := ah
end;

function TRect.Area: integer;
begin
  Area := w * h
end;

var s: TShape; r: TRect; p: PShape;
begin
  s.Init('point', 1, 2);
  r.Init('rect', 3, 4, 5, 6);
  s.Show;
  r.Show;
  r.Move(10, 20);
  r.Show;
  p := @r;
  writeln('via pointer: ', p^.Area);
  p^.Show;
  with r do writeln('with: ', name, ' ', w, 'x', h, ' = ', Area)
end.
