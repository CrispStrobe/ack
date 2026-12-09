#
(*
  (c) copyright 1988 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*)

(*$R-*)
IMPLEMENTATION MODULE InOut ;
(*
  Module:	Wirth's Input/Output module
  Author:	Ceriel J.H. Jacobs
  Version:	$Id$
*)

#ifdef __ACK
#include <ack/plat.h>
#endif
#ifndef ACKCONF_M2_INOUT_DIRECT
#define ACKCONF_M2_INOUT_DIRECT 0
#endif
(* ACKCONF_M2_INOUT_DIRECT 1 (<ack/plat.h>): standard input and output are
   file descriptors 0 and 1, read and written a character at a time without
   Streams, and the number errors of ReadInt and ReadCard go to file
   descriptor 2 without Traps. For targets without a file system (i51):
   the Open procedures accept only "-" (the standard stream) and otherwise
   return Done = FALSE, as OpenStream does there. *)
#if ACKCONF_M2_INOUT_DIRECT
  FROM	StripUnix IMPORT	read, write, isatty;
  FROM	SYSTEM IMPORT	ADR;
#else
  IMPORT	Streams;
  FROM	Traps IMPORT	Message;
#endif
  FROM	Conversions IMPORT
			ConvertCardinal, ConvertInteger,
			ConvertOctal, ConvertHex;

  CONST	TAB = 11C;

#ifndef ACKCONF_M2_NUMBUF
#define ACKCONF_M2_NUMBUF 256
#endif
  (* WriteInt and friends format into this buffer, then pass it by value
     to WriteString, so it costs twice its size in stack: small platforms
     set ACKCONF_M2_NUMBUF in <ack/plat.h>. *)
  TYPE	numbuf = ARRAY[0 .. ACKCONF_M2_NUMBUF-1] OF CHAR;	(* spaces: "0..X" would be one cpp token *)

  VAR	unread: BOOLEAN;
	unreadch: CHAR;
#if ACKCONF_M2_INOUT_DIRECT

  PROCEDURE ReadIn(VAR c: CHAR): BOOLEAN;
  BEGIN
	IF read(0, ADR(c), 1) = 1 THEN
		RETURN TRUE;
	END;
	c := 0C;
	RETURN FALSE;
  END ReadIn;

  PROCEDURE WriteTo(fd: INTEGER; c: CHAR);
  BEGIN
	IF write(fd, ADR(c), 1) < 0 THEN END;
  END WriteTo;

  PROCEDURE Message(str: ARRAY OF CHAR);
  (* Traps.Message without a source file or program name. *)
  VAR i: CARDINAL;
  BEGIN
	WriteTo(2, ':');
	WriteTo(2, ' ');
	i := 0;
	WHILE (i <= HIGH(str)) AND (str[i] # 0C) DO
		INC(i);
	END;
	IF write(2, ADR(str), i) < 0 THEN END;
	WriteTo(2, 12C);
  END Message;
#else
	CurrIn, CurrOut: Streams.Stream;
	result: Streams.StreamResult;
#endif

  PROCEDURE Read(VAR c : CHAR);

  BEGIN
	IF unread THEN
		unread := FALSE;
		c := unreadch;
		Done := TRUE;
	ELSE
#if ACKCONF_M2_INOUT_DIRECT
		Done := ReadIn(c);
#else
		Streams.Read(CurrIn, c, result);
		Done := result = Streams.succeeded;
#endif
	END;
  END Read;

  PROCEDURE UnRead(ch: CHAR);
  BEGIN
	unread := TRUE;
	unreadch := ch;
  END UnRead;

  PROCEDURE Write(c: CHAR);
  BEGIN
#if ACKCONF_M2_INOUT_DIRECT
	WriteTo(1, c);
#else
	Streams.Write(CurrOut, c, result);
#endif
  END Write;

  PROCEDURE OpenInput(defext: ARRAY OF CHAR);
  VAR namebuf : ARRAY [1..128] OF CHAR;
  BEGIN
#if ! ACKCONF_M2_INOUT_DIRECT
	IF CurrIn # Streams.InputStream THEN
		Streams.CloseStream(CurrIn, result);
	END;
#endif
	MakeFileName("Name of input file: ", defext, namebuf);
	IF NOT Done THEN RETURN; END;
	openinput(namebuf);
  END OpenInput;

  PROCEDURE OpenInputFile(filename: ARRAY OF CHAR);
  BEGIN
#if ! ACKCONF_M2_INOUT_DIRECT
	IF CurrIn # Streams.InputStream THEN
		Streams.CloseStream(CurrIn, result);
	END;
#endif
	openinput(filename);
  END OpenInputFile;

  PROCEDURE openinput(namebuf: ARRAY OF CHAR);
  BEGIN
	IF (namebuf[0] = '-') AND (namebuf[1] = 0C) THEN
#if ! ACKCONF_M2_INOUT_DIRECT
		CurrIn := Streams.InputStream;
#endif
		Done := TRUE;
	ELSE
#if ACKCONF_M2_INOUT_DIRECT
		Done := FALSE;
#else
		Streams.OpenStream(CurrIn, namebuf, Streams.text,
				   Streams.reading, result);
		Done := result = Streams.succeeded;
#endif
	END;
  END openinput;

  PROCEDURE CloseInput;
  BEGIN
#if ! ACKCONF_M2_INOUT_DIRECT
	IF CurrIn # Streams.InputStream THEN
		Streams.CloseStream(CurrIn, result);
	END;
	CurrIn := Streams.InputStream;
#endif
  END CloseInput;

  PROCEDURE OpenOutput(defext: ARRAY OF CHAR);
  VAR namebuf : ARRAY [1..128] OF CHAR;
  BEGIN
#if ! ACKCONF_M2_INOUT_DIRECT
	IF CurrOut # Streams.OutputStream THEN
		Streams.CloseStream(CurrOut, result);
	END;
#endif
	MakeFileName("Name of output file: ", defext, namebuf);
	IF NOT Done THEN RETURN; END;
	openoutput(namebuf);
  END OpenOutput;

  PROCEDURE OpenOutputFile(filename: ARRAY OF CHAR);
  BEGIN
#if ! ACKCONF_M2_INOUT_DIRECT
	IF CurrOut # Streams.OutputStream THEN
		Streams.CloseStream(CurrOut, result);
	END;
#endif
	openoutput(filename);
  END OpenOutputFile;

  PROCEDURE openoutput(namebuf: ARRAY OF CHAR);
  BEGIN
	IF (namebuf[1] = '-') AND (namebuf[2] = 0C) THEN
#if ! ACKCONF_M2_INOUT_DIRECT
		CurrOut := Streams.OutputStream;
#endif
		Done := TRUE;
	ELSE
#if ACKCONF_M2_INOUT_DIRECT
		Done := FALSE;
#else
		Streams.OpenStream(CurrOut, namebuf, Streams.text,
				   Streams.writing, result);
		Done := result = Streams.succeeded;
#endif
	END;
  END openoutput;

  PROCEDURE CloseOutput;
  BEGIN
#if ! ACKCONF_M2_INOUT_DIRECT
	IF CurrOut # Streams.OutputStream THEN
		Streams.CloseStream(CurrOut, result);
	END;
	CurrOut := Streams.OutputStream;
#endif
  END CloseOutput;

  PROCEDURE MakeFileName(prompt, defext : ARRAY OF CHAR;
		       VAR buf : ARRAY OF CHAR);
  VAR	i : INTEGER;
	j : CARDINAL;
  BEGIN
	Done := TRUE;
#if ACKCONF_M2_INOUT_DIRECT
	IF isatty(0) # 0 THEN
#else
	IF Streams.isatty(Streams.InputStream, result) THEN
#endif
		XWriteString(prompt);
	END;
	XReadString(buf);
	i := 0;
	WHILE buf[i] # 0C DO i := i + 1 END;
	IF i # 0 THEN
		i := i - 1;
		IF buf[i] = '.' THEN
	    		FOR j := 0 TO HIGH(defext) DO
				i := i + 1;
				buf[i] := defext[j];
	    		END;
	    		buf[i+1] := 0C;
		END;
		RETURN;
	END;
	Done := FALSE;
  END MakeFileName;

  PROCEDURE ReadInt(VAR integ : INTEGER);
  CONST
    	SAFELIMITDIV10 = MAX(INTEGER) DIV 10;
    	SAFELIMITREM10 = MAX(INTEGER) MOD 10;
  TYPE
	itype = [0..31];
	ibuf =  ARRAY itype OF CHAR;
  VAR
    	int : INTEGER;
    	neg : BOOLEAN;
    	safedigit: [0 .. 9];
    	chvalue: CARDINAL;
	buf : ibuf;
	index : itype;
  BEGIN
    	ReadString(buf);
	IF NOT Done THEN
		RETURN
	END;
	index := 0;
    	IF buf[index] = '-' THEN
		neg := TRUE;
		INC(index);
    	ELSIF buf[index] = '+' THEN
		neg := FALSE;
		INC(index);
    	ELSE
		neg := FALSE
    	END;

    	safedigit := SAFELIMITREM10;
    	IF neg THEN safedigit := safedigit + 1 END;
    	int := 0;
	WHILE (buf[index] >= '0') & (buf[index] <= '9') DO
  		chvalue := ORD(buf[index]) - ORD('0');
	   	IF (int > SAFELIMITDIV10) OR 
		   ( (int = SAFELIMITDIV10) AND
		     (chvalue > safedigit)) THEN
			Message("integer too large");
			HALT;
	    	ELSE
			int := 10*int + VAL(INTEGER, chvalue);
			INC(index)
	    	END;
	END;
	IF neg THEN
   		integ := -int
	ELSE
		integ := int
	END;
	IF buf[index] > " " THEN
		Message("illegal integer");
		HALT;
	END;
	Done := TRUE;
  END ReadInt;

  PROCEDURE ReadCard(VAR card : CARDINAL);
  CONST
    	SAFELIMITDIV10 = MAX(CARDINAL) DIV 10;
    	SAFELIMITREM10 = MAX(CARDINAL) MOD 10;

  TYPE
	itype = [0..31];
	ibuf =  ARRAY itype OF CHAR;
    
  VAR
    	int : CARDINAL;
    	index  : itype;
	buf : ibuf;
    	safedigit: [0 .. 9];
    	chvalue: CARDINAL;
  BEGIN
    	ReadString(buf);
	IF NOT Done THEN RETURN; END;
	index := 0;
    	safedigit := SAFELIMITREM10;
    	int := 0;
	WHILE (buf[index] >= '0') & (buf[index] <= '9') DO
  		chvalue := ORD(buf[index]) - ORD('0');
	    	IF (int > SAFELIMITDIV10) OR 
		   ( (int = SAFELIMITDIV10) AND
		     (chvalue > safedigit)) THEN
			Message("cardinal too large");
			HALT;
	    	ELSE
			int := 10*int + chvalue;
			INC(index);
	    	END;
	END;
	IF buf[index] > " " THEN
		Message("illegal cardinal");
		HALT;
	END;
	card := int;
	Done := TRUE;
  END ReadCard;

  PROCEDURE ReadString(VAR s : ARRAY OF CHAR);
  TYPE charset = SET OF CHAR;
  VAR	i : CARDINAL;
    	ch : CHAR;

  BEGIN
    	i := 0;
	REPEAT
		Read(ch);
	UNTIL NOT (ch IN charset{' ', TAB, 12C, 15C});
	IF NOT Done THEN
		RETURN;
	END;
	UnRead(ch);
    	REPEAT
		Read(ch);
		termCH := ch;
		IF i <= HIGH(s) THEN
			s[i] := ch;
			IF (NOT Done) OR (ch <= " ") THEN
				s[i] := 0C;
			END;
		END;
		INC(i);
    	UNTIL (NOT Done) OR (ch <= " ");
	IF Done THEN UnRead(ch); END;
  END ReadString;

  PROCEDURE XReadString(VAR s : ARRAY OF CHAR);
  VAR	j : CARDINAL;
    	ch : CHAR;

  BEGIN
	j := 0;
	LOOP
#if ACKCONF_M2_INOUT_DIRECT
		IF NOT ReadIn(ch) THEN
			EXIT;
		END;
#else
		Streams.Read(Streams.InputStream, ch, result);
		IF result # Streams.succeeded THEN
			EXIT;
		END;
#endif
		IF ch <= " " THEN
			s[j] := 0C;
			EXIT;
		END;
		IF j < HIGH(s) THEN
			s[j] := ch;
			INC(j);
		END;
	END;
  END XReadString;

  PROCEDURE XWriteString(s: ARRAY OF CHAR);
  VAR i: CARDINAL;
  BEGIN
	i := 0;
	LOOP
		IF (i <= HIGH(s)) AND (s[i] # 0C) THEN
#if ACKCONF_M2_INOUT_DIRECT
			WriteTo(1, s[i]);
#else
			Streams.Write(Streams.OutputStream, s[i], result);
#endif
			INC(i);
		ELSE
			EXIT;
		END;
	END;
  END XWriteString;

  PROCEDURE WriteCard(card, width : CARDINAL);
  VAR
    	buf : numbuf;
  BEGIN
	ConvertCardinal(card, width, buf);
	WriteString(buf);
  END WriteCard;

  PROCEDURE WriteInt(int : INTEGER; width : CARDINAL);
  VAR
    	buf : numbuf;
  BEGIN
    	ConvertInteger(int, width, buf);
	WriteString(buf);
  END WriteInt;

  PROCEDURE WriteHex(card, width : CARDINAL);
  VAR
    	buf : numbuf;
  BEGIN
	ConvertHex(card, width, buf);
	WriteString(buf);
  END WriteHex;

  PROCEDURE WriteLn;
  BEGIN
    	Write(EOL)
  END WriteLn;

  PROCEDURE WriteOct(card, width : CARDINAL);
  VAR
    	buf : numbuf;
  BEGIN
    	ConvertOctal(card, width, buf);
	WriteString(buf);
  END WriteOct;

  PROCEDURE WriteString(str : ARRAY OF CHAR);
  VAR
    	nbytes : CARDINAL;
  BEGIN
    	nbytes := 0;
    	WHILE (nbytes <= HIGH(str)) AND (str[nbytes] # 0C) DO
		Write(str[nbytes]);
		INC(nbytes)
    	END;
  END WriteString;

BEGIN	(* InOut initialization *)
#if ! ACKCONF_M2_INOUT_DIRECT
	CurrIn := Streams.InputStream;
	CurrOut := Streams.OutputStream;
#endif
	unread := FALSE;
END InOut.
