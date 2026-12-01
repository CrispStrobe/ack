MODULE m;
FROM EM IMPORT TRP;
VAR i,sum,product: INTEGER;
PROCEDURE square(x: INTEGER): INTEGER;
BEGIN RETURN x*x END square;
PROCEDURE add(VAR value: INTEGER; x: INTEGER);
BEGIN value:=value+square(x) END add;
BEGIN sum:=0; product:=1;
FOR i:=1 TO 6 DO add(sum,i); product:=product*i END;
IF (sum#91) OR (product#720) THEN TRP(123) END
END m.
