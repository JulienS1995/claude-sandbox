#include <math.h>
#include <stdlib.h>
#define R 4
/* ride: rung r enters (mode 0) at an N[r]-day closing high seen live, or (mode 1) after a fall to z<=-lev[r] once price turns up by b daily moves.
   exits: trail: fall of k daily moves from the peak, armed after a gain of `arm`; wick: fall of w daily moves within h bars from the highest price in that window, while the gain is >= warm; plus the 10-day closing low, daily (floor=1).
   after a trail or wick sale: back in when price makes a new high over the peak it was sold under, or on a fresh entry signal after a reset. ev: check every ev bars */
int ride(int n,int s0,const double*o,const double*c,const double*mu,const double*sd,const double*vol,const double*dhi,const double*dlo,int mode,const double*lev,double b,double k,double arm,double w,int h,double warm,int floor_,int re,int ev,const signed char*gate,const double*size,double cost,double*eq,double*st){
  double cash=100,q[R]={0},e[R]={0},pk[R]={0},lo[R]={0},sold[R]={0};int tr=0,win=0,m=0;double P=100,dd=0,inv=0;
  for(int i=s0;i<n-1;i++){double x=c[i],f=o[i+1],E=cash;for(int r=0;r<R;r++)E+=q[r]*x;if(E>P)P=E;if(1-E/P>dd)dd=1-E/P;inv+=1-cash/E;if((i-s0)%96==0)eq[m++]=E;
    if(i%ev)continue;double v=vol[i];if(!(v<5)||isnan(dhi[i]))continue;int close=(i%96)==95;
    double top=x;if(w>0)for(int j=1;j<=h;j++)if(c[i-j]>top)top=c[i-j];
    double z=sd[i]>0?(x-mu[i])/sd[i]:0,lim=size?size[i]:1;
    for(int r=0;r<R;r++){double H=dhi[i+(long)r*n];
      if(q[r]>0){if(x>pk[r])pk[r]=x;int s=0;
        if(k>0&&pk[r]>=e[r]*(1+arm)&&x<=pk[r]*(1-k*v))s=1;
        if(w>0&&x>=e[r]*(1+warm)&&x<=top*(1-w*v))s=1;
        if(floor_&&(close||floor_>1)&&x<=dlo[i]*(floor_==3?1-.5*v:1))s=2;
        if(s){cash+=q[r]*f*(1-cost);tr++;win+=f*(1-cost)>e[r]*(1+cost);q[r]=0;sold[r]=s==1?pk[r]:0;lo[r]=0;}}
      else{int g=0;
        if(sold[r]>0&&re&&x>sold[r])g=1;
        if(mode==0){if(!sold[r]&&x>=H)g=1;if(sold[r]&&close&&x<=dlo[i])sold[r]=0;}
        else{if(z<=-lev[r]){if(lo[r]==0||x<lo[r])lo[r]=x;}else if(lo[r]>0&&x<lo[r])lo[r]=x;if(lo[r]>0&&x>=lo[r]*(1+b*v)){g=1;}if(z>0)lo[r]=0;}
        if(g&&(!gate||gate[i])){double a=E*lim/R;if(a>cash)a=cash;if(a>E*.005){q[r]=a/(f*(1+cost));e[r]=f;pk[r]=x;cash-=a;sold[r]=0;lo[r]=0;}}}
    }}
  double E=cash;for(int r=0;r<R;r++)E+=q[r]*c[n-1];eq[m++]=E;st[0]=E;st[1]=dd;st[2]=tr;st[3]=tr?(double)win/tr:0;st[4]=inv/(n-1-s0);return m;}
