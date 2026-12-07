PROGRAM hello(input, output);

(* Pascal on win32. *)

VAR
	i, n: integer;
	s: packed array[1..8] of char;

BEGIN
	writeln('Hello from Pascal on win32');
	n := 0;
	FOR i := 1 TO 10 DO
		n := n + i;
	writeln('sum 1..10 = ', n:1);
	s := 'pascal00';
	writeln('string = ', s)
END.
