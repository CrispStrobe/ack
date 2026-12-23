/* Structures and locals beyond the reach of one load, large constants, and long
 * long values in registers that the return value also needs. */
int printf(const char*,...);
typedef long long L; typedef unsigned long long U;
struct T{int f;char a[5000];int x;L l;short h;unsigned char c;struct{int u,v,w;}s;}t,tt[3]; 
int ff(struct T*p){p->x=5;p->l=0x123456789abLL;p->h=-7;p->c=250;p->s.v=9;p->s.w=-3;return p->x+p->h+p->c+p->s.v+p->s.w;}
L fl(struct T*p){return p->l+p->x;} int *fa(struct T*p){return &p->s.w;} 
int loc(int n){struct T a;int i;a.f=n;a.x=n*2;a.l=n;a.h=n+1;a.c=n;a.s.u=4;a.s.w=8;for(i=0;i<5000;i++)a.a[i]=i;a.l+=a.a[4999];return a.f+a.x+(int)a.l+a.h+a.c+a.s.u+a.s.w+a.a[7];}
int idx(int i){return tt[i].x+=i,tt[i].x;} int idc(void){tt[2].x=8;tt[1].l=5;return tt[2].x+(int)tt[1].l;}
unsigned s0(unsigned x){return x>>0;} int s1(int x){return (x>>0)+(x<<0);} unsigned sv(unsigned x,int n){return (x>>n)+(x<<n);}
L gl[3]={1,-2,0x7000000080000000LL}; L pl(L*a,L*b){return *a+*b;} L sw(L*a,int i,int j){L t=a[i];a[i]=a[j];a[j]=t;return a[i]-a[j];}
L many(L a,L b,L c,L*d){return a*b-c/ *d+(a^b)+(c&*d)+(a<<3)+(b>>5);}
int big(int x){return x+100000;} int big2(int x){return x-100000;} int big3(int x){return (x+70000)*3-(x-5000);}
char *pb(char*p){return p+100000;} char*pc(char*p){return p-4097;} char *pd(char *p){p+=4096;return p-1;}
int step(short*p,int n){int s=0;while(n--){s+=*p;p-=2;}return s;} short H[9]={1,-2,3,-4,5,-6,7,-8,9};
struct Q{int a,b,c;}q[4]={{1,2,3},{4,5,6},{7,8,9},{10,11,12}}; int qs(struct Q*p,int n){int s=0;while(n--){s=s*2+p->b;p--;}return s;} int qq(int**p){int s=*(*p)++;s+=*(*p)--;*p+=3;return s+**p;}
int dv(int x){return x/-7*100+x%-7+x/-1+x/7;} int mi(int x){return x*-12+x*11+x*13+x*24+x*-1+x*100;} unsigned du(unsigned x){return x/10+x%10+x/3u;}
int main(void){int *p=(int*)q; int i;
printf("%d %x %d %d\n",ff(&t),(int)fl(&t),*fa(&t),loc(100));printf("%d %d %d\n",idx(1),idc(),(int)(fa(&t)-&t.x));
printf("%u %d %u\n",s0(0x80000001u),s1(-9),sv(0xdeadbeefu,4));printf("%x %x\n",(int)pl(gl,gl+2),(int)(pl(gl+1,gl+2)>>32));
printf("%x %x\n",(int)sw(gl,0,2),(int)(gl[0]>>32));{L m=many(12345678901LL,-98765LL,777777777777LL,gl+1);printf("%x %x\n",(int)m,(int)(m>>32));}
printf("%d %d %d\n",big(5),big2(5),big3(-6));printf("%d %d %d\n",(int)(pb((char*)&t)-(char*)&t),(int)(pc((char*)&t+9999)-(char*)&t),(int)(pd((char*)&t)-(char*)&t));
printf("%d %d %d\n",step(H+8,4),qs(q+3,4),qq(&p));for(i=-23;i<24;i+=7)printf("%d %d %u\n",dv(i),mi(i),du(i));return 0;}
