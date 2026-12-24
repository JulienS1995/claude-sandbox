// portfolio simulator: C coins, 4 rungs each. build: gcc -O3 -march=native -shared -fPIC
#include <math.h>
#include <stdlib.h>
#include <string.h>
#define R 4
// roll: rolling mean, sd, min, max of close over w bars (NaN until full)
void roll(const double*c,int n,int w,double*mu,double*sd,double*lo,double*hi){
  int*a=malloc(n*sizeof(int)),*b=malloc(n*sizeof(int));int ah=0,at=0,bh=0,bt=0,s=0;while(s<n&&isnan(c[s]))s++;
  double S=0,Q=0,z=s<n?c[s]:0;
  for(int i=0;i<n;i++){mu[i]=sd[i]=lo[i]=hi[i]=NAN;if(i<s)continue;double x=c[i]-z;S+=x;Q+=x*x;if(i-w>=s){double y=c[i-w]-z;S-=y;Q-=y*y;}
    while(at>ah&&c[a[at-1]]>=c[i])at--;a[at++]=i;while(a[ah]<=i-w)ah++;while(bt>bh&&c[b[bt-1]]<=c[i])bt--;b[bt++]=i;while(b[bh]<=i-w)bh++;
    if(i-s+1>=w){mu[i]=S/w+z;double v=Q/w-(S/w)*(S/w);sd[i]=v>0?sqrt(v):0;lo[i]=c[a[ah]];hi[i]=c[b[bh]];}}
  free(a);free(b);}
typedef struct{int etype;double lev[R];int xtype;double xa,xb;double stop;int filt;double conf;double cap;int step;} P;
/* etype 0: z-score, 1: range position. xtype 0 middle,1 mirrored,2 trailing(xa start, xb share kept),3 fixed profit xa, 4: top zone reached then falls xb from the peak
   up[c][i]: 1 when the long trend is up */
int run(const P*p,int C,int n,int s0,const double*o,const double*c,const double*mu,const double*sd,const double*lo,const double*hi,const signed char*up,double cost,double*eq,int every,double*st){
  double cash=100;double q[8][R]={0},e[8][R]={0},pk[8][R]={0},bot[8][R]={0};int arm[8][R],zone[8][R]={0};for(int k=0;k<C;k++)for(int r=0;r<R;r++)arm[k][r]=1;
  int tr=0,win=0;double inv=0,peak=100,dd=0,sumr=0;int m=0;
  for(int i=s0;i<n-1;i++){
    double E=cash;for(int k=0;k<C;k++){double x=c[k*n+i];if(isnan(x))continue;for(int r=0;r<R;r++)E+=q[k][r]*x;}
    if(E>peak)peak=E;if(1-E/peak>dd)dd=1-E/peak;inv+=1-cash/E;if((i-s0)%every==0)eq[m++]=E;
    if(i%p->step)continue;
    for(int k=0;k<C;k++){long j=(long)k*n+i;double x=c[j],f=o[j+1];if(isnan(x)||isnan(mu[j])||isnan(f)||sd[j]<=0)continue;
      double v=p->etype==0?(x-mu[j])/sd[j]:hi[j]>lo[j]?(x-lo[j])/(hi[j]-lo[j]):.5;
      for(int r=0;r<R;r++){double L=p->etype==0?-p->lev[r]:p->lev[r];int low=v<=L;
        if(q[k][r]>0){ if(x>pk[k][r])pk[k][r]=x;double en=e[k][r];int s=0;
          double top=p->etype==0?p->lev[r]:1-p->lev[r];
          if(p->xtype==0)s=p->etype==0?v>=0:v>=.5;else if(p->xtype==1)s=v>=top;else if(p->xtype==3)s=x>=en*(1+p->xa);
          else if(p->xtype==2)s=pk[k][r]>=en*(1+p->xa)&&x<=en+p->xb*(pk[k][r]-en);
          else if(p->xtype==4){if(v>=top)zone[k][r]=1;s=zone[k][r]&&x<=pk[k][r]*(1-p->xb);}
          int stp=p->stop>0&&x<=en*(1-p->stop);
          if(p->filt==2&&!up[j]&&!s)stp=1;
          if(s||stp){double g=q[k][r]*f*(1-cost);cash+=g;double rr=f*(1-cost)/(en*(1+cost))-1;sumr+=rr;tr++;win+=rr>0;q[k][r]=0;arm[k][r]=stp?0:1;zone[k][r]=0;bot[k][r]=0;}
        } else {
          if(!low){ if(p->etype==0?v>=0:v>=.5)arm[k][r]=1; if(p->conf<=0||(p->etype==0?v>=0:v>=.5)){bot[k][r]=0;} }
          if(low&&arm[k][r]&&(bot[k][r]==0||x<bot[k][r]))bot[k][r]=x; else if(bot[k][r]>0&&x<bot[k][r])bot[k][r]=x;
          int go=p->conf>0?(bot[k][r]>0&&x>=bot[k][r]*(1+p->conf)&&(p->etype==0?v<0:v<.5)):low;
          if(go&&arm[k][r]&&(!p->filt||up[j])){double w=E*p->cap/R;if(w>cash)w=cash;if(w>=E*.01){q[k][r]=w/(f*(1+cost));e[k][r]=f;pk[k][r]=f;cash-=w;zone[k][r]=0;bot[k][r]=0;}}
        }}}}
  double E=cash;for(int k=0;k<C;k++)for(int r=0;r<R;r++)if(q[k][r]>0)E+=q[k][r]*c[k*n+n-1];eq[m++]=E;
  st[0]=E;st[1]=dd;st[2]=tr;st[3]=tr?(double)win/tr:0;st[4]=inv/(n-1-s0);st[5]=tr?sumr/tr:0;return m;}
