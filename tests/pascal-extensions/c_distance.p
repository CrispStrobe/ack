program cdistance(output);
function distance3(i, j: integer): integer; extern;
function distance20(i, j: integer): integer; extern;
begin
	writeln(distance3(7, 2):1, ' ', distance3(2, 7):1);
	writeln(distance20(9, 0):1, ' ', distance20(0, 9):1)
end.
