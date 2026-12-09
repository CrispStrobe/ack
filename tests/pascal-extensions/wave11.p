program wave11.pas;
uses SysUtils, Math, StrUtils, Crt, Types;

const
  HexDigits : array[0..15] of char = '0123456789ABCDEF';
  Days : array[1..3, 1..6] of char = ('first ', 'second', 'third ');
  Vowels = ['a', 'e', 'i', 'o', 'u'];
  DynC : array of integer = (10, 20, 30);
  BaseLit = 16#2A;
  Base11 = 11#a;
  PowConst = 2 ** 10;
  PowRealConst = 2.0 ** 3;
  StrConst = 'ABCDEF';

type
  TCharArr = array[1..10] of char;
  TColor = (Red, Green, Blue);
  TColorSet = set of TColor;
  TByteSet = set of 0..255;
  TDynBytes = TArray<Byte>;
  TWideVar = record
    tag: integer;
    case k: integer of
      1: (a: integer);
      30000: (b: integer);
  end;

var
  InitVal: integer value 77;
  InitStrA, InitStrB: string(20) value 'hi';
  DynV: Types.TIntegerDynArray = (3, 1, 4);
  CSet: TColorSet = [Red, Blue];
  BSet: TByteSet;
  ca1, ca2: TCharArr;
  s, s2: string;
  q, r, i, sum: integer;
  rv: real;
  pc: PChar;
  pv: ^TWideVar;
  bb: TDynBytes;
  ba, bc: Types.TIntegerDynArray;
  ch: char;
  col: TColor;

procedure ShowArr(a: TCharArr); forward;
procedure ShowArr(a: TCharArr);
begin
  writeln('arr:', a);
end;

function AccStr(x: string): string;
var k: integer;
begin
  AccStr := '';
  for k := 1 to length(x) do
    AccStr += x[k];
end;

function CountUp(n: integer): integer;
var k: integer;
begin
  CountUp := 0;
  for k := 1 to n do
    inc(CountUp);
end;

function ExplicitRes(x: integer) = res: integer;
begin
  res := x * 3 + 1;
end;

function MakeSeq(n: integer): Types.TIntegerDynArray;
var k: integer;
begin
  SetLength(MakeSeq, n);
  for k := 0 to n - 1 do
    MakeSeq[k] := k * 2 + 1;
end;

procedure OutPut(x: integer);
begin
  writeln('shadow:', x);
end;

begin
  { Empty string write + width }
  write('['); write('':3); writeln(']');
  writeln('');

  { Unpacked char array assign, compare, typed const, param }
  ca1 := 'Hello';
  ca2 := 'Hello';
  ShowArr(ca1);
  writeln('cmp:', ca1 = ca2, ' ', ca1 <> 'World     ');
  writeln('tc:', HexDigits[10], HexDigits[15], ' ', Days[2]);
  writeln('scidx:', StrConst[1], StrConst[6]);

  { Power operator ** and chained unary signs }
  writeln('pow:', 3 ** 4, ' ', PowConst, ' ', round(PowRealConst), ' ', --42);

  { Base#digits literals }
  writeln('base:', BaseLit, ' ', Base11);

  { Const sets, 0..255 byte sets, and for..in over sets }
  s := '';
  for ch in Vowels do
    s := s + ch;
  writeln('vowels:', s);
  sum := 0;
  for col in CSet do
    sum := sum + ord(col) + 1;
  writeln('cset:', sum);
  BSet := [200, 250];
  writeln('bset:', 200 in BSet, ' ', 250 in BSet, ' ', 199 in BSet);

  { Dynamic array typed consts, initialized vars, TArray<Byte>, Copy/Concat }
  writeln('dync:', length(DynC), ':', DynC[0], ',', DynC[2]);
  writeln('dynv:', length(DynV), ':', DynV[0], ',', DynV[2]);
  ba := Copy(DynC, 1, 2);
  bc := Concat(ba, DynV);
  writeln('dacp:', length(ba), ',', ba[0], ' ', length(bc), ',', bc[0], ',', bc[4]);
  SetLength(bb, 2);
  bb[0] := 9; bb[1] := 12;
  writeln('tarr:', bb[0] + bb[1]);

  { Function-name +=, inc, SetLength, explicit result name, shadow OutPut }
  writeln('acc:', AccStr('abc'), ' cnt:', CountUp(5), ' eres:', ExplicitRes(4));
  ba := MakeSeq(3);
  writeln('seq:', ba[0], ',', ba[1], ',', ba[2]);
  OutPut(99);

  { ISO value initializers and string slice }
  writeln('valinit:', InitVal, ' ', InitStrA, ' ', InitStrB);
  s := 'HelloWorld';
  writeln('slice:', s[1..5], '-', s[6..10]);

  { DivMod, 2-arg Val (int and real), PChar(ShortString), StringReplace, LeftStr/RightStr }
  DivMod(23, 5, q, r);
  writeln('divmod:', q, ',', r);
  Val('123', i);
  Val('3.5', rv);
  writeln('val2:', i, ' ', rv:0:1);
  s := 'foo bar foo';
  s2 := StringReplace(s, 'foo', 'baz', [rfReplaceAll]);
  writeln('rep:', s2, ' lr:', LeftStr(s2, 3), '/', RightStr(s2, 3));
  pc := PChar(s2);
  writeln('pchar:', pc);

  { Pointer typecast deref on LHS }
  i := 0;
  PInteger(@i)^ := 555;
  writeln('ptrcast:', i);

  { Wide variant record tag }
  new(pv, 30000);
  pv^.k := 30000;
  pv^.b := 888;
  writeln('widevar:', pv^.k, ',', pv^.b);
  dispose(pv, 30000);
end.
