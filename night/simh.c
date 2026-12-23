// daily portfolio simulator. P[T][N] close prices (0 = not trading), W[T][N] target weights decided on day t's close and traded at t+lag's close.
// col 0 is BTC. S[T] = target weight of a 1x BTC short. cash earns `ry`, short costs `sc` a year.
#include <math.h>
#include <string.h>
int run(int T,int N,const double*P,const double*W,const double*S,int a,int b,int lag,double cost,double band,double cap,double brk,int cool,double sc,double ry,double per,double*curve,double*out){
  double q[64],sv=0,sr=1;int st=0;memset(q,0,sizeof q);double cash=1,peak=1;int halt=0,tr=0,brks=0;double turn=0;
  for(int t=a;t<b;t++){
    const double*p=P+t*N; cash*=1+ry/per;
    double sp=sv>0?fmax(1e-6,2-p[0]/sr-sc*(t-st)/per):0, eq=cash+sv*sp; for(int i=0;i<N;i++) if(q[i]>0) eq+=q[i]*p[i];
    if(halt&&t>=halt){halt=0;peak=eq;} if(eq>peak)peak=eq;
    int trip=0; if(brk>0&&!halt&&eq<=peak*(1-brk)){halt=t+cool;trip=1;brks++;}
    if(trip||(!halt&&t-lag>=0)){
      const double*w=W+(t-lag)*N; double e0=eq;
      for(int pass=0;pass<2;pass++){          // sells first
        for(int i=0;i<=N;i++){
          double x,now,pr;
          if(i<N){pr=p[i]; if(pr<=0)continue; x=trip?0:w[i]; now=q[i]*pr/e0;} else {x=trip?0:S[t-lag]; now=sv*sp/e0;}
          double d=x-now; int go=fabs(d)>=band||(x==0&&now>0)||(i<N&&now>cap+.01&&d<0); if(!go||(d>0)!=(pass==1))continue;
          double v=d*e0; if(v>0&&v>cash/(1+cost))v=cash/(1+cost); if(fabs(v)<1e-9)continue;
          cash-=v+fabs(v)*cost;turn+=fabs(v)/e0;tr++;
          if(i<N){q[i]+=v/pr;if(x==0||q[i]<0)q[i]=0;}
          else{ if(sv<=0){sr=p[0];st=t;sp=1;} sv+=v/sp; if(x==0||sv<0)sv=0;}
        }}
      sp=sv>0?fmax(1e-6,2-p[0]/sr-sc*(t-st)/per):0; eq=cash+sv*sp; for(int i=0;i<N;i++) if(q[i]>0) eq+=q[i]*p[i];
    }
    curve[t-a]=eq;
  }
  out[0]=tr;out[1]=brks;out[2]=turn;return 0;}
