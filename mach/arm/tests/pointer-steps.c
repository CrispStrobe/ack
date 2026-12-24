/* Forms that the code generator handled wrongly: a pointer that moves down or by
 * more than one element, multiplication by 12, division by a negative constant,
 * and offsets that do not fit in one instruction. */
int printf(const char*,...);
int A[8]={1,2,3,4,5,6,7,8}; unsigned char B[8]={1,2,3,4,5,6,7,8}; short H[4]={-1,-2,300,400};
int dn(int *p,int n){int s=0;while(n--)s=s*3+*p--;return s;}
int up2(int *p,int n){int s=0;while(n--){s=s*3+*p;p+=2;}return s;}
int st2(int *p,int n){while(n--){int v=*p;p+=2;n+=v&0;}return *p;}
int skip(int *p){int a=*p++;int *q=p;p+=3;return a+*q+*p;}
int bdn(unsigned char *p,int n){int s=0;while(n--)s=s*3+*p--;return s;}
void wdn(int *p,int n){while(n--)*p--=n;}
void bwdn(unsigned char *p,int n){while(n--)*p--=n;}
int pp(int **p){return *(*p)--;}
int pq(unsigned char **p){return *(*p)--;}
void ppw(int **p,int v){*(*p)--=v;}
void pqw(unsigned char **p,int v){*(*p)--=v;}
int m12(int x){return x*12;} unsigned u12(unsigned x){return x*12;}
int d3(int x){return x/-3;} int r3(int x){return x%-3;}
int m6(int x){return x*6;} int m7(int x){return x*7;} int m10(int x){return x*10;} int mn(int x){return x*-5;}
int far_(void){int big[1200];int i;for(i=0;i<1200;i++)big[i]=i;return big[3]+big[1100]+big[1199];}
struct T{char a[5000];int x;}t; int ff(struct T*p){p->x=5;return p->x+1;}
int hs(short*p){int s=0,i;for(i=0;i<4;i++)s+=*p++;return s;}
int sh(int x,int n){return (x<<n)^(x>>n)^((unsigned)x>>n);}
int main(void){int *p=A+7;unsigned char*q=B+7;
printf("%d %d %d %d\n",dn(A+7,4),up2(A,3),skip(A),bdn(B+7,4));
wdn(A+7,3);bwdn(B+7,3);printf("%d %d %d %d %d %d\n",A[7],A[6],A[5],B[7],B[6],B[5]);
printf("%d",pp(&p));printf(" %d\n",(int)(p-A));printf("%d",pq(&q));printf(" %d\n",(int)(q-B));
p=A+4;q=B+4;ppw(&p,77);pqw(&q,78);printf("%d %d %d %d\n",A[4],(int)(p-A),B[4],(int)(q-B));
printf("%d %d %u %d %d %d %d\n",m12(-1),m12(0x20000000),u12(0x30000000u),d3(10),d3(-10),r3(10),r3(-10));
printf("%d %d %d %d\n",m6(-7),m7(-7),m10(-7),mn(9));printf("%d %d %d %d\n",far_(),ff(&t),hs(H),sh(-12345,5));return 0;}
