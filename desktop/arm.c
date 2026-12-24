/* Orthographic software renderer, millimetres. No GPU or OpenGL driver needed. */
#include <stdint.h>
#include <math.h>
#include <stdlib.h>
#define TAU 6.28318530718f
#define N 48
typedef struct {float x,y,z;} V;
typedef struct {V p,u,v,t;} Frame;
typedef struct {V p,c;} Vertex;
static V add(V a,V b){return (V){a.x+b.x,a.y+b.y,a.z+b.z};}
static V mul(V a,float s){return (V){a.x*s,a.y*s,a.z*s};}
static float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static V cross(V a,V b){return (V){a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
static V unit(V a){return mul(a,1/sqrtf(dot(a,a)));}
static float k,ux,uy;
static Frame along(float s) {
    // Rotate material axes without twisting about the backbone.
    float a=s*k/600, c=cosf(a), b=sinf(a), d=1-c;
    float r=k<1e-5f?0:600*d/k, z=k<1e-5f?s:600*b/k;
    return (Frame){{ux*r,uy*r,z},{1-ux*ux*d,-ux*uy*d,-ux*b},
                   {-ux*uy*d,1-uy*uy*d,-uy*b},{ux*b,uy*b,c}};
}
static int w,h,pitch;
static uint32_t *rgb;
static float *depth;
static float zoom,ox,oy;
static V right,up,eye;
static V project(V p) {
    return (V){ox+zoom*dot(p,right),oy-zoom*dot(p,up),dot(p,eye)};
}
static unsigned byte(float v){return (unsigned)fminf(255,fmaxf(v,0));}
static void triangle(Vertex a,Vertex b,Vertex c) {
    V p=a.p,q=b.p,r=c.p;
    float dx=q.x-p.x,dy=q.y-p.y,ex=r.x-p.x,ey=r.y-p.y;
    float det=dx*ey-dy*ex;
    if(fabsf(det)<0.00001f) return;
    int left=fmaxf(0,ceilf(fminf(p.x,fminf(q.x,r.x))));
    int last=fminf(w-1,fmaxf(p.x,fmaxf(q.x,r.x)));
    int top=fmaxf(0,ceilf(fminf(p.y,fminf(q.y,r.y))));
    int bottom=fminf(h-1,fmaxf(p.y,fmaxf(q.y,r.y)));
    for(int y=top;y<=bottom;y++) for(int x=left;x<=last;x++){
        float l=((x-p.x)*ey-(y-p.y)*ex)/det;
        float m=((y-p.y)*dx-(x-p.x)*dy)/det;
        float n=1-l-m;
        if(l<-.0001f || m<-.0001f || n<-.0001f) continue;
        float z=p.z*n+q.z*l+r.z*m;
        if(z<=depth[y*w+x]) continue;
        depth[y*w+x]=z;
        V color=add(add(mul(a.c,n),mul(b.c,l)),mul(c.c,m));
        rgb[y*pitch+x]=(byte(color.x)<<16)|(byte(color.y)<<8)|byte(color.z);
    }
}
static const V metal={167,194,207}, black={38,54,68}, rubber={23,35,47},
    teal={47,222,200}, gold={249,159,73}, white={205,228,235};
static Vertex vertex(V p,V n,V mat) {
    float x=dot(n,right),y=dot(n,up),z=dot(n,eye);
    float light=fmaxf(0,-.55f*x+.68f*y+.48f*z);
    float shine=powf(fmaxf(0,-.315f*x+.39f*y+.865f*z),26);
    float edge=powf(fmaxf(0,.89f*x+.32f*y+.32f*z),6);
    float glow=mat.y>210 && mat.x<70 ? .36f:0;
    V col=mul(mat,.34f+.68f*light+.16f*y+glow);
    col=add(col,mul((V){150,167,180},shine));
    col=add(col,mul((V){49,120,154},edge));
    return (Vertex){project(p),col};
}
static V radial(Frame f,int i,int sides){
    float a=TAU*i/sides;
    return add(mul(f.u,cosf(a)),mul(f.v,sinf(a)));
}
static void join(Vertex *a,Vertex *b,int sides) {
    for(int i=0;i<sides;i++){
        int j=(i+1)%sides;
        triangle(a[i],a[j],b[j]); triangle(a[i],b[j],b[i]);
    }
}
// Surface of revolution around the local tangent at one material point.
static void band(Frame f,float z,float r,float z2,float r2,V color) {
    Vertex a[N],b[N];
    for(int i=0;i<N;i++){
        V v=radial(f,i,N);
        V normal=unit(add(mul(v,z2-z),mul(f.t,r-r2)));
        a[i]=vertex(add(f.p,add(mul(f.t,z),mul(v,r))),normal,color);
        b[i]=vertex(add(f.p,add(mul(f.t,z2),mul(v,r2))),normal,color);
    }
    join(a,b,N);
}
static void tube(float offset,float angle,float radius,V color) {
    Vertex a[2][16];
    for(int j=0;j<=90;j++) {
        Frame f=along(600.0f*j/90);
        V p=add(f.p,add(mul(f.u,offset*cosf(angle)),mul(f.v,offset*sinf(angle))));
        for(int i=0;i<16;i++){
            V normal=radial(f,i,16);
            a[j%2][i]=vertex(add(p,mul(normal,radius)),normal,color);
        }
        if(j) join(a[(j-1)%2],a[j%2],16);
    }
}
__declspec(dllexport) void render(uint32_t *pixels,float *buffer,int width,int height,
    int stride,float az,float el,float size,float cx,float cy,float bx,float by,float guide) {
    rgb=pixels; depth=buffer; w=width; h=height; pitch=stride;
    zoom=size; ox=cx; oy=cy;
    for(int i=0;i<w*h;i++) depth[i]=-5000;
    right=(V){cosf(az),sinf(az),0};
    eye=(V){sinf(az)*cosf(el),-cosf(az)*cosf(el),sinf(el)};
    up=cross(eye,right);
    k=hypotf(bx,by);
    ux=k?bx/k:1; uy=k?by/k:0;
    float outer=guide+6, foot=fmaxf(67,outer+28);
    Frame base=along(0);
    band(base,-36,foot-4,-32,foot,rubber);
    band(base,-32,foot,-20,foot,black);
    band(base,-20,foot,-18,foot,teal);
    band(base,-18,foot,-11,foot,black);
    band(base,-11,foot,-8,foot-4,metal);
    band(base,-8,foot-4,-8,0,black);
    band(base,-8,outer+9,-3,outer+9,rubber);
    band(base,-3,outer+9,0,outer+5,metal);
    band(base,0,outer+5,0,0,black);
    for(int i=0;i<8;i++) {
        Frame bolt=base;
        bolt.p=add(base.p,mul(radial(base,i,8),foot-13));
        band(bolt,-8,3.2f,-6,3,metal);
        band(bolt,-6,3,-6,1.5f,white);
        band(bolt,-6,1.5f,-6,0,rubber);
    }
    float core=fminf(10,guide*.5f);
    tube(0,0,core,black);
    for(int i=0;i<4;i++) tube(guide,TAU*i/4,1.6f,i%2?gold:teal);
    for(int j=1;j<=15;j++){
        Frame f=along(j*38.0f);
        band(f,-10,core,-7,core+3,rubber);
        band(f,-7,core+3,-5,core+3,black);
        band(f,-5,core,-5,outer-2,metal);
        band(f,-5,outer-2,-3,outer,white);
        band(f,-3,outer,-1,outer,metal);
        band(f,-1,outer,1,outer,black);
        band(f,1,outer,3,outer,metal);
        band(f,3,outer,5,outer-2,white);
        band(f,5,outer-2,5,core,metal);
        band(f,5,core+3,8,core+3,rubber);
        band(f,8,core+3,10,core,black);
        for(int i=0;i<4;i++){
            Frame g=f; g.p=add(f.p,mul(radial(f,i,4),guide));
            band(g,5.1f,3.8f,5.1f,1.6f,black);
        }
    }
    Frame tip=along(600);
    band(tip,-22,outer-5,-18,outer,black);
    band(tip,-18,outer,-10,outer,black);
    band(tip,-10,outer,-7,outer,teal);
    band(tip,-7,outer,-2,outer-3,black);
    band(tip,-2,outer-3,0,outer-7,metal);
    band(tip,0,outer-7,0,0,black);
    band(tip,.2f,outer*.41f,.2f,0,teal);
}
