# Saca del .glb del Tigre Salvatierra la lámina de tatuajes y pantaloneta que usa el juego (script tigT de index.html, en base64)
# uso: python peleador.py modelo.glb tigre.webp   (necesita numpy, scipy y pillow)
import sys
import struct,json,io,numpy as np
from PIL import Image
def leer(f):
    d=open(f,'rb').read();n=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+n]);b=d[20+n+8:]
    def A(i):
        a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];t={5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']];k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        return np.frombuffer(b,t,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
    p=j['meshes'][0]['primitives'][0];v=j['bufferViews'][j['images'][0]['bufferView']]
    return A(p['attributes']['POSITION']).astype(float),A(p['attributes']['TEXCOORD_0']).astype(float),A(p['indices']).reshape(-1,3).astype(int),np.array(Image.open(io.BytesIO(b[v.get('byteOffset',0):][:v['byteLength']])).convert('RGB'))
# saca los tatuajes del .glb por rayos desde dentro del cuerpo (así los brazos y guantes no tapan nada)
P,U,T,I=leer(sys.argv[1]);P=(P+[0,.5,0])*1.787;A=P[T];UV=U[T];If=I.astype(float)
def rayos(O,D,cand):
    a=A[cand];e1=a[:,1]-a[:,0];e2=a[:,2]-a[:,0];h=np.cross(D[:,None],e2[None]);d=(h*e1[None]).sum(2);ok=abs(d)>1e-12;f=1/np.where(ok,d,1);s=O[:,None]-a[None,:,0]
    u=f*(s*h).sum(2);q=np.cross(s,e1[None]);v=f*(D[:,None]*q).sum(2);t=f*(q*e2[None]).sum(2);t=np.where(ok&(u>=-1e-4)&(v>=-1e-4)&(u+v<=1.0002)&(t>1e-4),t,9e9)
    k=t.argmin(1);i=np.arange(len(D));r=t[i,k];u=u[i,k][:,None];v=v[i,k][:,None];w=UV[cand][k];uv=w[:,0]*(1-u-v)+w[:,1]*u+w[:,2]*v
    x=np.clip(uv[:,0]*1024-.5,0,1022.99);y=np.clip(uv[:,1]*1024-.5,0,1022.99);x0=x.astype(int);y0=y.astype(int);fx=(x-x0)[:,None];fy=(y-y0)[:,None]
    c=(If[y0,x0]*(1-fx)+If[y0,x0+1]*fx)*(1-fy)+(If[y0+1,x0]*(1-fx)+If[y0+1,x0+1]*fx)*fy;c[r>1e9]=np.nan;return c,r
lo,hi=A[:,:,1].min(1),A[:,:,1].max(1);N=512
def plano(sg):
    o=np.zeros((N,N,3))
    for j in range(N):
        y=1.53-.48*(j+.5)/N;x=sg*(-.24+.48*(np.arange(N)+.5)/N);c=(lo<=y)&(hi>=y);O=np.c_[x,np.full(N,y),np.zeros(N)];o[j]=rayos(O,np.tile([0,0,float(sg)],(N,1)),np.where(c)[0])[0]
    return o
def manga(s):
    o=np.zeros((N,N,3));cx,cz=s*.235,-.03
    for j in range(N):
        y=1.44-(.58*(j+.5)/N-.06)*1.06;c=np.where((lo<=y)&(hi>=y))[0];an=((np.arange(N)+.5)/N-.5)*2*np.pi;D=np.c_[np.cos(an)*s,0*an,np.sin(an)]
        for _ in range(3):
            C,r=rayos(np.tile([cx,y,cz],(N,1)),D,c);m=r<.075
            if m.sum()>40:q=np.c_[cx+D[:,0]*r,cz+D[:,2]*r][m];cx,cz=(np.array([cx,cz])*.5+(q.min(0)+q.max(0))/4)
        C[~m]=np.nan;o[j]=C
    return o
Z={'pecho':plano(1),'espalda':plano(-1),'izq':manga(1)}
from PIL import ImageDraw
from scipy.ndimage import gaussian_filter as G,zoom,map_coordinates as mc
S=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
N=512;yy,xx=np.mgrid[0:N,0:N]
def plana(c,k=.75):
    l=c@[.3,.55,.15];b=np.stack([G(l,40)]*3,2);return c*(1-k+k*72/np.maximum(b,12))
def big(a):return np.stack([zoom(a[...,i],2,order=3) for i in range(a.shape[2])],2)
def nit(c):return np.clip(c+1.1*(c-np.stack([G(c[...,i],2.2) for i in range(3)],2))+.5*(c-np.stack([G(c[...,i],7) for i in range(3)],2)),0,255)
def tinta(c,m):
    r,g,b=np.moveaxis(c,2,0);l=c@[.3,.55,.15];red=(r-g)/np.maximum(r,20);d=np.maximum(S(.19,.11,red),S(.42,.58,(r-b)/np.maximum(r,20)));d=np.maximum(d,S(75,45,l))
    return S(.18,.55,G(d,4))*m
ch=np.nan_to_num(Z['pecho']);bk=np.nan_to_num(Z['espalda'])
# los dos hombros iguales: el lado sin tinta toma la del otro
w=S(150,95,xx)[...,None];ch=ch*(1-w)+ch[:,::-1]*w
w=S(430,470,xx)[...,None];bk=bk*(1-w)+bk[:,::-1]*w
rn=np.random.default_rng(5);ond=G(rn.normal(size=(N,N)),9)*150
def poli(p):
    m=Image.new('L',(N,N),0);ImageDraw.Draw(m).polygon(p,fill=255);m=G(np.array(m)/255.,9);return S(.42,.58,m+ond*.03)
mch=poli([(-40,70),(60,92),(150,86),(256,92),(362,86),(452,92),(552,70),(552,330),(450,292),(400,304),(262,312),(256,300),(250,312),(112,304),(62,292),(-40,330)])
mbk=poli([(-40,80),(60,62),(110,46),(215,52),(262,44),(300,52),(402,46),(452,62),(552,80),(552,260),(440,222),(335,232),(318,300),(300,345),(200,345),(165,300),(135,232),(72,222),(-40,260)])
bk[:,:][(bk.sum(2)<30)]=(70,58,48)
ch[:,:][(ch.sum(2)<30)]=(70,62,55)
def negra(c):  # tinta mas marcada: contraste local, tono frio y fondo oscuro; los dorados se quedan
    l=c@[.3,.55,.15];m=G(l,22);sd=np.sqrt(G((l-m)**2,22))+6;z_=np.clip((l-m)/sd,-2.2,2.6);n=58+30*z_;o=c/np.maximum(l,8)[...,None];g=l*0+1
    o=g[...,None]*(.36*o+.64*np.array([.93,1.0,1.10]));return np.clip(o*n[...,None],6,235)
def tira(c,m):c=plana(c,.35)*1.05;return np.dstack([c,np.clip(m,0,1)*255])
# manga: solo la zona limpia del brazo tatuado, repetida en espejo para cubrirlo entero
iz=Z['izq'];src=np.nan_to_num(iz[272:448]);h=len(src);src=plana(src,.9)
b=40;src2=src.copy();k=(np.arange(b)/b/2)[None,:,None]  # cierre sin costura alrededor del brazo
L=src[:,:b].copy();R=src[:,-b:][:,::-1].copy();src2[:,:b]=L*(.5+k)+R*(.5-k);src2[:,-b:]=(R*(.5+k)+L*(.5-k))[:,::-1]
i=np.arange(N);t=(i+20)%(2*h);t=np.where(t<h,t,2*h-1-t);mg=src2[t]
real=~np.isnan(iz[...,0])&(yy>165)&(yy<470);k=S(.55,.95,G(real.astype(float),8)*1.0)*real;mg=mg*(1-k[...,None])+plana(np.where(np.isnan(iz),90,iz),.9)*k[...,None]
mg=(mg-mg.mean((0,1)))*1.55+mg.mean((0,1))*.95
mg[:,:30]=mg[:,:30]*(.5+np.arange(30)/60)[None,:,None]+mg[:,-30:][:,::-1]*(.5-np.arange(30)/60)[None,:,None]
am=np.full((N,N),.97)
A=np.zeros((2048,2048,4))
for (o,c,a) in [((0,0),ch,mch),((0,1),bk,mbk),((1,0),mg,None)]:
    q=tira(c,a) if a is not None else np.dstack([c,am*255]);q=big(q);q[...,:3]=negra(nit(q[...,:3]));A[o[0]*1024:o[0]*1024+1024,o[1]*1024:o[1]*1024+1024]=q
# pantaloneta: la del modelo (panel de rayas blancas a un lado, franja roja al otro) en naranja
K=2;W=1024*K;H=502*K
def lado(back):
    im=Image.new('RGB',(W,H),(240,98,10));d=ImageDraw.Draw(im);X=lambda x:(x+.28)/.56*W;Y=lambda y:(1.055-y)/.455*H
    s=1 if back else -1;rng=np.random.default_rng(3+back)
    # panel de rayas: se angosta a media altura, como en el modelo
    ys=np.linspace(.93,.60,60);an=lambda y:.085+.055*np.cos((y-.80)/.16*np.pi*2-.6)*(.6+.4*(y<.78))+.10*max(0,.74-y)
    wb=lambda y:max(.045,.012+an(y)*(.62 if not back else .5));edge=lambda y:.245-wb(y)
    pol=[(X(s*.3),Y(ys[0]))]+[(X(s*edge(y)),Y(y)) for y in ys]+[(X(s*.3),Y(.6))]
    M=Image.new('L',(W,H),0);ImageDraw.Draw(M).polygon(pol,fill=255)
    st=Image.new('RGB',(W,H),(38,16,10));sd=ImageDraw.Draw(st)
    for n in range(30):
        y0=.945-.0125*n;pts=[];lo_=[]
        for u in np.linspace(0,1,26):
            x=.07+.21*u;c=.020*np.sin(u*3.1+n*.55)-.012*(u-.5)**2*4+.003*np.sin(u*13+n*2.1);th=.0030*(1+.35*np.sin(u*9+n*1.7))
            pts.append((X(s*x),Y(y0+c+th)));lo_.append((X(s*x),Y(y0+c-th)))
        sd.polygon(pts+lo_[::-1],fill=(244,240,230))
    im.paste(st,(0,0),M);d=ImageDraw.Draw(im);d.line(pol[1:-1],fill=(250,246,238),width=9*K)
    # franja roja con vivo blanco en el otro costado
    f=lambda y:.172+.10*max(0,.95-y)*.35
    yy_=np.linspace(1.02,.60,40)
    for a,bb,c in((-.016,.07,(250,246,238)),(-.011,.07,(176,14,20))):d.polygon([(X(-s*(f(y)+a)),Y(y)) for y in yy_]+[(X(-s*(f(y)+bb)),Y(y)) for y in yy_[::-1]],fill=c)
    d.rectangle([0,0,W,Y(1.018)],fill=(205,72,4));d.rectangle([0,Y(1.0225),W,Y(1.0195)],fill=(250,246,238));d.rectangle([0,Y(.637),W,H],fill=(205,72,4));d.rectangle([0,Y(.641),W,Y(.638)],fill=(250,246,238))
    return im.resize((1024,502),Image.LANCZOS)
sh=np.zeros((1024,1024,3));sh[:502]=np.array(lado(0));sh[502:1004]=np.array(lado(1));sh[1004:]=sh[1003]
A[1024:,1024:]=np.dstack([sh,np.full((1024,1024),255)])
A=A.clip(0,255).astype('uint8');im=Image.fromarray(A);im.save(sys.argv[2],quality=80,alpha_quality=70,method=6)
