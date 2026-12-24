#include <math.h>
#define R 4
/* one coin. reg[i]: trend on. rung r buys on a pullback of d[r]*vol from the highest price since the trend began or since its last sale, or after `wait` bars; sells when the price is z[r] sds over its mean (z>=90: never), and all when the trend ends.
   vol: daily move size as a share */
int hyb(int n,int s0,const double*o,const double*c,const double*mu,const double*sd,const double*vol,const signed char*reg,const double*d,const double*z,int wait,double stop,double cost,const double*size,double*eq,double*st){
  double cash=100,q[R]={0},e[R]={0},hi[R]={0};int since[R]={0},tr=0,win=0,m=0;double pk=100,dd=0,inv=0;int was=0;int off[R]={0};
  for(int i=s0;i<n-1;i++){double x=c[i],f=o[i+1],E=cash;for(int r=0;r<R;r++)E+=q[r]*x;if(E>pk)pk=E;if(1-E/pk>dd)dd=1-E/pk;inv+=1-cash/E;if((i-s0)%96==0)eq[m++]=E;
    int g=reg[i];if(g&&!was)for(int r=0;r<R;r++){hi[r]=x;since[r]=i;off[r]=0;}
    double lim=size?size[i]:1;
    for(int r=0;r<R;r++){
      if(q[r]>0){int s=!g||(sd[i]>0&&(x-mu[i])/sd[i]>=z[r]),p=stop>0&&x<=e[r]*(1-stop);if(s||p){double v=q[r]*f*(1-cost);cash+=v;tr++;win+=f*(1-cost)>e[r]*(1+cost);q[r]=0;hi[r]=x;since[r]=i;off[r]=1;}}
      else if(g){if(x>hi[r])hi[r]=x;int late=wait>0&&!off[r]&&i-since[r]>=wait;double dep=d[r]*vol[i];if(off[r]&&dep<.5*vol[i])dep=.5*vol[i]>0?1.*vol[i]:dep;if(x<=hi[r]*(1-dep)||late){double w=E*lim/R;if(w>cash)w=cash;if(w>E*.005){q[r]=w/(f*(1+cost));e[r]=f;cash-=w;}}}
    }was=g;}
  double E=cash;for(int r=0;r<R;r++)E+=q[r]*c[n-1];eq[m++]=E;st[0]=E;st[1]=dd;st[2]=tr;st[3]=tr?(double)win/tr:0;st[4]=inv/(n-1-s0);return m;}
