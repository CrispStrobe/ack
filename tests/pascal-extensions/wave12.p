program wave12_test;
uses SysUtils, StrUtils, Math, DateUtils, Classes;

type
  TAlfa = packed array[1..10] of char;
  TPackedRec = packed record
    name: TAlfa;
    code: integer;
  end;
  TCity = record
    name: string[24];
    pop: integer;
  end;
  TSmallSet = set of 0..15;
  TSub = 3..6;
  TNodePtr = ^TNode;
  TNode = record
    v: integer;
    next: TNodePtr;
  end;
  TRecWithArr = record
    buf: array[2..9] of integer;
  end;
  TWord2 = array[0..1] of integer;
  TInt2 = array[1..2] of integer;
  TIntCube = array of array of array of integer;

const
  Alpha = 'ABCDEF';
  Cities: array of TCity = (
    (name: 'Lagos'; pop: 21),
    (name: 'Cairo'; pop: 15),
    (name: 'Nairobi'; pop: 5)
  );
  SArr: array[0..2] of TSmallSet = ([0], [2, 4], [1..3]);
  Mat2D: array[1..2, 1..2] of integer = ((10, 20), (30, 40));

function AddProt(protected a, b: integer): integer;
begin
  Result := a + b;
end;

procedure ThrowBoom;
begin
  raise Exception.Create('boom-12');
end;

var
  pr: TPackedRec;
  al: TAlfa;
  da, db: array of integer;
  cube: TIntCube;
  s1, s2: TSmallSet;
  x: real;
  i, sum, idx, fin_ran: integer;
  subv: TSub;
  row: TInt2;
  p: TNodePtr;
  ca: array['A'..'D'] of integer;
  st15: string(15);
  pair: array[0..1] of integer;
  sl: TStringList;
  item: string;
  city: TCity;
begin
  { 1. Packed non-word-multiple record field }
  al := 'HelloWorld';
  pr.name := al;
  pr.code := 42;
  writeln('packed:', pr.name, ':', pr.code:1);

  { 2. Dynamic array typed constant of records }
  sum := 0;
  for city in Cities do
    sum := sum + city.pop;
  writeln('cities:', Length(Cities):1, ':', Cities[1].name, ':', sum:1);

  { 3. Typed constant array of sets & symmetric difference >< }
  s1 := SArr[1] >< SArr[2];
  sum := 0;
  for i in s1 do
    sum := sum * 10 + i;
  writeln('symdiff:', sum:1);

  { 4. Octal, binary, /=, protected }
  x := 20.0;
  x /= 4;
  writeln('lit:', &017:1, ':', %10101:1, ':', trunc(x):1, ':', AddProt(7, 8):1);

  { 5. Dynamic array + / += and 3D SetLength + Finalize }
  da := [1, 2];
  da += [3, 4];
  db := da + [5];
  sum := 0;
  for i in db do sum := sum + i;
  SetLength(cube, 2, 2, 2);
  cube[1][0][1] := 99;
  writeln('dyn:', Length(db):1, ':', sum:1, ':', cube[1][0][1]:1);
  Finalize(cube);
  writeln('finlen:', Length(cube):1);

  { 6. for..in ordinal type, 2D array, New(TPtrType), LHS cast }
  sum := 0;
  for subv in TSub do sum := sum + subv;
  for row in Mat2D do sum := sum + row[1] + row[2];
  p := New(TNodePtr);
  p^.v := 77;
  p^.next := nil;
  pair[0] := 1; pair[1] := 2;
  TWord2(pair)[1] := 55;
  writeln('misc:', sum:1, ':', p^.v:1, ':', pair[1]:1);
  Dispose(p);

  { 7. High/Low on const string, record field, char-indexed array; Length(char); .capacity }
  st15 := 'abc';
  writeln('hl:', Low(Alpha):1, ':', High(Alpha):1, ':', Low(TRecWithArr.buf):1, ':',
          High(TRecWithArr.buf):1, ':', Low(ca), ':', High(ca), ':',
          Length('Z'):1, ':', st15.capacity:1);

  { 8. try..except..finally + raise + Exception.Create }
  fin_ran := 0;
  try
    try
      ThrowBoom;
      writeln('BAD');
    finally
      fin_ran := 1;
    end;
  except
    on e: Exception do
      writeln('exc:', fin_ran:1, ':', e.Message);
  end;

  { 9. TStringList }
  sl := TStringList.Create;
  try
    sl.Add('cherry');
    sl.Add('apple');
    sl.Add('banana');
    sl.Sort;
    sl[1] := 'apricot';
    writeln('tsl:', sl.Count:1, ':', sl.Strings[0], ':', sl[1], ':', sl.IndexOf('cherry'):1);
    writeln('tslc:', sl.CommaText);
    sl.Delimiter := '|';
    sl.StrictDelimiter := true;
    sl.DelimitedText := 'one|two|three';
    sl.Sort;
    sum := 0;
    for item in sl do
      sum := sum + Length(item);
    writeln('tsld:', sl.Count:1, ':', sum:1, ':', sl.Find('three', idx):1, ':', idx:1);
  finally
    sl.Free;
  end;

  { 10. DefaultFormatSettings & Wave 12 builtins }
  writeln('fmt:', DefaultFormatSettings.LongDayNames[1], ':',
          DefaultFormatSettings.ShortMonthNames[12], ':',
          DefaultFormatSettings.DecimalSeparator);
  writeln('str:', IntToBin(10, 6), ':', Dec2Numb(255, 4, 16), ':', Hex2Dec('FF'):1, ':',
          ReverseString('abcd'), ':', DelChars('a-b-c', '-'));
  writeln('str2:', AnsiReplaceStr('foo bar foo', 'foo', 'X'), ':',
          SameText('AbC', 'abc'):1, ':', PadLeft('7', 3, '0'), ':',
          RPos('a', 'abracadabra'):1, ':', CountChar('abracadabra', 'a'):1, ':',
          Index('hello world', 'world'):1, ':', SubStr('abcdef', 2, 3));
  writeln('math:', PopCnt(15):1, ':', Hi($1234):1, ':', Lo($1234):1, ':', Swap($0102):1, ':',
          IfThen(true, 'yes', 'no'), ':', InRange(5, 1, 10):1, ':',
          EnsureRange(20, 1, 10):1, ':', IsLeapYear(2024):1, ':',
          WeeksInYear(2020):1, ':', DaysBetween(EncodeDate(2024, 1, 1), EncodeDate(2024, 1, 11)):1, ':',
          trunc(Hypot(3.0, 4.0)):1, ':', trunc(FMod(10.0, 3.0)):1, ':', ord(MaxChar):1);
end.
