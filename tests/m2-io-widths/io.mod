#ifndef TRANSFER_BYTES
#define TRANSFER_BYTES 4096
#endif
#if USE_STRIPPED
#define READER StripUnix
#define WRITER Unix
#else
#define READER Unix
#define WRITER StripUnix
#endif
MODULE io;
FROM SYSTEM IMPORT ADDRESS, ADR;
FROM TestIO IMPORT testbuffer, testbytes, testfinish;
IMPORT Unix, StripUnix, Streams, InOut;
CONST count = TRANSFER_BYTES;
VAR fd: INTEGER;
    i: CARDINAL;
    amount, expected: LONGINT;
    buffer: ADDRESS;
    filename: ARRAY[0..31] OF CHAR;
    stream: Streams.Stream;
    result: Streams.StreamResult;
    ch: CHAR;
BEGIN
  buffer := testbuffer();
  IF buffer = NIL THEN testfinish(2) END;
  expected := count;
  filename := 'input.bin';
  fd := Unix.open(ADR(filename), 0);
  IF fd < 0 THEN testfinish(2) END;
  amount := READER.read(fd, buffer, count);
  IF amount # expected THEN testfinish(2) END;
  IF testbytes(WRONG_EXPECTATION) = 0 THEN
#if WRONG_EXPECTATION
    testfinish(91)
#else
    testfinish(2)
#endif
  END;
  amount := READER.read(fd, buffer, 1);
  IF amount # 0D THEN testfinish(2) END;
  IF Unix.close(fd) # 0 THEN testfinish(2) END;
  amount := READER.read(-1, buffer, 1);
  IF (amount # -1D) OR (Unix.errno # Unix.EBADF) OR
      (StripUnix.errno # Unix.EBADF) THEN testfinish(2) END;

  filename := 'raw.bin';
  fd := Unix.creat(ADR(filename), 600B);
  IF fd < 0 THEN testfinish(2) END;
  amount := WRITER.write(fd, buffer, count);
  IF amount # expected THEN testfinish(2) END;
  amount := WRITER.write(fd, buffer, 0);
  IF amount # 0D THEN testfinish(2) END;
  IF Unix.close(fd) # 0 THEN testfinish(2) END;
  amount := WRITER.write(-1, buffer, 1);
  IF (amount # -1D) OR (Unix.errno # Unix.EBADF) THEN testfinish(2) END;

  Streams.OpenStream(stream, 'buffered.bin', Streams.text,
                     Streams.writing, result);
  IF result # Streams.succeeded THEN testfinish(2) END;
  Streams.SetStreamBuffering(stream, Streams.blockbuffered, result);
  IF result # Streams.succeeded THEN testfinish(2) END;
  FOR i := 0 TO 2999 DO
    Streams.Write(stream, CHR(65 + i MOD 26), result);
    IF result # Streams.succeeded THEN testfinish(2) END
  END;
  Streams.CloseStream(stream, result);
  IF result # Streams.succeeded THEN testfinish(2) END;
  Streams.OpenStream(stream, 'buffered.bin', Streams.text,
                     Streams.reading, result);
  IF result # Streams.succeeded THEN testfinish(2) END;
  FOR i := 0 TO 2999 DO
    Streams.Read(stream, ch, result);
    IF (result # Streams.succeeded) OR (ORD(ch) # 65 + i MOD 26)
      THEN testfinish(2) END
  END;
  Streams.Read(stream, ch, result);
  IF result # Streams.endoffile THEN testfinish(2) END;
  Streams.CloseStream(stream, result);
  IF result # Streams.succeeded THEN testfinish(2) END;
  InOut.Read(ch);
  IF ch # 'Q' THEN testfinish(2) END;
  InOut.Read(ch);
  IF ch # 12C THEN testfinish(2) END;
  InOut.WriteString('M2 buffered I/O'); InOut.WriteLn;
  Streams.FlushStream(Streams.OutputStream, result);
  IF result # Streams.succeeded THEN testfinish(2) END;
  testfinish(0)
END io.
