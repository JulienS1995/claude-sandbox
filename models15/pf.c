#include <math.h>
/* portfolio of C coins. fr: wanted share of its cap (0..1) at each bar; trades at the next open when it changes, and trims to the cap once a day when over */
int pf(int C,int n,int s0,const double*o,const double*c,const double*fr,double cap,double cost,double*eq,double*st){
  double cash=100,q[8]={0},pk=100,dd=0,inv=0;int m=0,tr=0;
  for(int i=s0;i<n-1;i++){double E=cash;for(int k=0;k<C;k++)E+=q[k]*c[k*(long)n+i];if(E>pk)pk=E;if(1-E/pk>dd)dd=1-E/pk;inv+=1-cash/E;if((i-s0)%96==0)eq[m++]=E;
    for(int p=0;p<2;p++)for(int k=0;k<C;k++){long j=k*(long)n+i;double f=fr[j],g=i>s0?fr[j-1]:0,x=o[j+1];if(f==g){if(p==0&&i%96==95&&q[k]*c[j]>E*cap*1.1){double d=q[k]-E*cap/c[j];q[k]-=d;cash+=d*x*(1-cost);tr++;}continue;}
      if(p==0&&f<g){double d=q[k]*(1-f/g);q[k]-=d;cash+=d*x*(1-cost);tr++;}
      if(p==1&&f>g){double w=E*cap*(f-g);if(w>cash)w=cash;if(w>E*.002){q[k]+=w/(x*(1+cost));cash-=w;tr++;}}}}
  double E=cash;for(int k=0;k<C;k++)E+=q[k]*c[k*(long)n+n-1];eq[m++]=E;st[0]=E;st[1]=dd;st[2]=tr;st[3]=inv/(n-1-s0);return m;}
/* four breakout rungs. live buys at a level seen on any bar; sell: 0 at the day's close, 1 on any bar (low) */
void rung(int n,const double*c,const double*lo,const double*hi,const double*dlo,const signed char*gate,int live,int sell,int ev,double*fr){
  int on[4]={0};for(int i=0;i<n;i++){int cl=i%96==95;for(int r=0;r<4;r++){double H=hi[i+(long)r*n];if(on[r]){if((cl&&c[i]<=dlo[i])||(sell&&lo[i]<=dlo[i]))on[r]=0;}else if(((live&&i%ev==ev-1)||cl)&&c[i]>=H&&gate[i])on[r]=1;}fr[i]=(on[0]+on[1]+on[2]+on[3])/4.;}}
