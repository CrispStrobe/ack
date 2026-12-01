      PROGRAM ARITHMETIC
      REAL X, R
      DOUBLE PRECISION D
      COMPLEX Z
      X=1.5
      R=X*X+2.25
      IF(ABS(R-4.5).GT.0.0001) STOP 1
      D=DSQRT(81.0D0)
      IF(DABS(D-9.0D0).GT.0.0000001D0) STOP 2
      Z=CMPLX(3.0,4.0)
      IF(ABS(CABS(Z)-5.0).GT.0.0001) STOP 3
      WRITE(*,'(A,F6.2,A,F6.2)') 'Fortran real=',R,' double=',D
      END
