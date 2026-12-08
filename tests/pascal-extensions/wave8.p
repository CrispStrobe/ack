program wave8_test;
uses SysUtils;

const
  banner = 'hello' + '-' + 'wave8';
  nums: array[0..3] of integer = (10, 20, 30, 40);
  signs: array[boolean] of char = ('-', '+');
  mat: array[0..1, 0..1] of double = ((1.5, 2.5), (3.0, 4.0));
  words: array[0..1] of string = ('alpha', 'beta');

type
  TIntArr = array of integer;
  TPair = record
    x, y: integer;
  end;
  PPair = ^TPair;
  TStaticArr = array[0..3] of integer;
  PStaticArr = ^TStaticArr;

function make_arr(n: integer): TIntArr; inline;
var
  res: TIntArr;
  i: integer;
begin
  if n <= 0 then
    exit(nil);
  setlength(res, n);
  for i := 0 to n - 1 do
    res[i] := (i + 1) * 5;
  exit(res);
end;

function sum_upto(n: integer): integer;
var
  s: integer;
begin
  s := 0;
  for n := 1 to n do
    s := s + n;
  exit(s);
end;

function greet(who: string): string;
begin
  exit('hi ' + who);
end;

var
  a: TIntArr;
  p: pinteger;
  pr: TPair;
  pp: PPair;
  pa: PStaticArr;
  ch: char;
  v, sum: integer;
  s: string;
  w: string;
  r: double;
begin
  writeln('banner=', banner);
  writeln('nums=', nums[0]:0, ' ', nums[3]:0, ' signs=', signs[false], signs[true]);
  writeln('mat=', trunc(mat[0, 0] + mat[1, 1] + 0.5):0, ' words=', words[0], ',', words[1]);

  a := make_arr(4);
  sum := 0;
  for v in a do
    sum := sum + v;
  writeln('dynarr=', length(a):0, ' sum=', sum:0);

  p := @nums[0];
  inc(p);
  writeln('ptr=', p^:0, ' idx=', p[2]:0);
  dec(p);
  writeln('ptr0=', p^:0);

  pr.x := 7;
  pr.y := 9;
  pp := @pr;
  writeln('autoderef=', pp.x:0, ',', pp.y:0);
  pa := @nums;
  writeln('autoarr=', pa[2]:0);

  r := double(3) / double(2);
  writeln('cast=', trunc(r * 10):0, ' ', integer('A'):0, ' ', char(66));

  writeln('exit=', sum_upto(5):0, ' ', greet('ack'));

  s := 'abc';
  write('forin_str=');
  for ch in s do
    write(upcase(ch));
  writeln;

  write('forin_arr=');
  for w in words do
    write(w, ';');
  writeln;

  writeln('predsucc=', pred(10, 3):0, ' ', succ('a', 3));
  writeln('stidef=', SysUtils.StrToIntDef('42', -1):0, ' ', SysUtils.StrToIntDef('bad', -9):0);
  if SysUtils.GetTickCount64 >= -2147483647 then
    writeln('tick=ok');
end.
