program oop_class;
{ Wave 13: Delphi/FPC classes: TClass.Create, properties, override,
  inherited, Free calling an overridden Destroy, ClassName }
{$mode objfpc}
type
  TAnimal = class
  private
    FName: string;
    FLegs: integer;
    function GetDescription: string;
    procedure SetLegs(n: integer);
  public
    constructor Create(const aName: string);
    destructor Destroy; override;
    function Sound: string; virtual;
    procedure Speak;
    property Name: string read FName write FName;
    property Legs: integer read FLegs write SetLegs;
    property Description: string read GetDescription;
  end;

  TDog = class(TAnimal)
  public
    Tricks: integer;
    constructor Create(const aName: string; aTricks: integer);
    destructor Destroy; override;
    function Sound: string; override;
  end;

  TNode = class
    Value: integer;
    Next: TNode;
  end;

constructor TAnimal.Create(const aName: string);
begin
  inherited Create;
  FName := aName;
  Legs := 4
end;

destructor TAnimal.Destroy;
begin
  writeln('destroying ', FName);
  inherited Destroy
end;

function TAnimal.GetDescription: string;
begin
  Result := FName + ' says ' + Sound
end;

procedure TAnimal.SetLegs(n: integer);
begin
  if n < 0 then n := 0;
  FLegs := n
end;

function TAnimal.Sound: string;
begin
  Result := '...'
end;

procedure TAnimal.Speak;
begin
  writeln(Description, ' (', Legs, ' legs)')
end;

constructor TDog.Create(const aName: string; aTricks: integer);
begin
  inherited Create(aName);
  Tricks := aTricks
end;

destructor TDog.Destroy;
begin
  writeln('dog with ', Tricks, ' tricks');
  inherited
end;

function TDog.Sound: string;
begin
  Sound := 'woof'
end;

var a, b: TAnimal; d: TDog; n, head: TNode; i, sum: integer;
begin
  a := TAnimal.Create('cat');
  d := TDog.Create('rex', 3);
  b := d;
  a.Speak;
  b.Speak;
  writeln(b.Sound, ' ', d.Tricks, ' ', b.Name);
  a.Legs := -2;
  a.Name := 'tom';
  writeln(a.Name, ' ', a.Legs);
  writeln(a.ClassName, ' ', b.ClassName);
  head := nil;
  for i := 1 to 5 do
  begin
    n := TNode.Create;
    n.Value := i * i;
    n.Next := head;
    head := n
  end;
  sum := 0;
  n := head;
  while n <> nil do begin sum := sum + n.Value; n := n.Next end;
  writeln('sum ', sum);
  a.Free;
  b.Free;
  if a <> nil then writeln('done')
end.
