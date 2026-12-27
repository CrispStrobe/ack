program bridge(input, output);
type
    vector = array[1..3] of integer;
var
    values: vector;
    version, count, delta, status: integer;

function applyvec(version, count: integer; var data: vector;
                  delta: integer): integer; extern;

begin
    readln(version, count, delta);
    values[1] := -70000;
    values[2] := 0;
    values[3] := 100000;
    status := applyvec(version, count, values, delta);
    writeln(status:1, ' ', values[1]:1, ' ', values[2]:1, ' ', values[3]:1);
    if status < 0 then halt(-status)
end.
