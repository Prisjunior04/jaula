# Segunda parte de cuerpo.py: cierra uniones, talla la definición muscular y empaqueta para el juego
import sys,json,struct,base64,numpy as np,scipy.sparse as sp,scipy.sparse.linalg as sl
OUT=sys.argv[1];z=dict(np.load(OUT+'/cuerpo.npz'));P0,R,PT,T0=[z[k] for k in('P0','R','PT','T0')];H=len(P0)
S=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1));B=lambda x,c,r:(lambda u:u*u*(3-2*u))(np.clip(1-abs(x-c)/r,0,1));g=lambda d,r:np.exp(-d*d/(r*r))
X,y,Z=R.T;q=.7071;t=(X-.2)*q-(y-1.44)*q;o=(X-.2)*q+(y-1.44)*q;br=(X>.17)&(y>.9);tela=(PT==4)|(PT==8)
_,inv=np.unique(np.round(R,4),axis=0,return_inverse=True);inv=inv.ravel()
def nor(P):
    n=np.zeros_like(P);f=np.cross(P[T0[:,1]]-P[T0[:,0]],P[T0[:,2]]-P[T0[:,0]])
    for k in range(3):np.add.at(n,T0[:,k],f)
    s=np.zeros((inv.max()+1,3));np.add.at(s,inv,n);n=s[inv];n[X<1e-5,0]=0;return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
E=np.concatenate([T0[:,[0,1]],T0[:,[1,2]],T0[:,[2,0]]]);oo=np.argsort(inv,kind='stable');m=inv[oo][:-1]==inv[oo][1:];co=np.c_[oo[:-1][m],oo[1:][m]];E=np.unique(np.sort(np.r_[E,co],1),axis=0)
A=sp.coo_matrix((np.ones(2*len(E)),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(H,H)).tocsr();A=sp.diags(1/np.maximum(np.asarray(A.sum(1)).ravel(),1))@A
def suave(D,n,seam=True):
    D=D.copy()
    for _ in range(n):
        D=.5*D+.5*(A@D)
        if D.ndim==2:D[X<1e-5,0]=0
    return D
cierre=S(.115,.215,y)*np.where(br,1-S(.44,.525,t),1)
D={k:suave(z['D_'+k],6)*cierre[:,None] for k in('atletico','musculo','delgado','grasa')}
import bpy
from mathutils.bvhtree import BVHTree
cin=np.where(tela&(y>.955))[0];n0=nor(P0);bk=S(.955,1.0,y)
sk=(PT==0)&(~br)&(y>.95)&(y<1.12);tf=T0[sk[T0].all(1)]
for k in D:
    bv=BVHTree.FromPolygons(z['Q_'+k].tolist(),z['T_'+k].tolist());C=P0+D[k];X_=D[k].copy()
    for i in cin:
        c,m_,_,dd=bv.find_nearest(C[i].tolist());c=np.array(c);m_=np.array(m_);h_=(C[i]-c)@m_;X_[i]=c+m_*np.clip(h_,.0035,.0065)-P0[i]
    X_[X<1e-5,0]=0;X_=suave(X_,3);D[k]=np.where(tela[:,None],D[k]+(X_-D[k])*bk[:,None],D[k])
C=P0+D['atletico'];n=nor(C)
# relieve fino del modelo anterior (abdomen, gemelos, cuádriceps) sin su forma de caja
hi=((P0-suave(P0,90))*nor(P0)).sum(1);hi=np.clip(suave(hi,3),-.006,.006)
piel=(PT==0)&(y<1.56)
torso_=(~br)&(y>1.0)
zona=piel*(np.where(br,.75,1.))*np.where((X<.115)&(y>1.0)&(y<1.33)&(Z>0),1.35,.8)*cierre
zona*=1-.8*S(.10,.14,X)*(~br)*S(1.0,1.05,y)*S(-.09,-.02,Z)*S(.09,.04,Z)          # costado liso: ahí estaba la caja
d=hi*zona*(1-.75*S(.025,.004,X)*torso_)
F=S(.0,.04,Z);K=S(.0,-.04,Z);torso=(~br)&(y>1.0)&(y<1.56);w=torso*1.
sg=lambda a,b:(lambda u:np.hypot(X-a[0]-(b[0]-a[0])*u,y-a[1]-(b[1]-a[1])*u))(np.clip(((X-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))/((b[0]-a[0])**2+(b[1]-a[1])**2),0,1))
# pecho, abdomen, serrato, oblicuo
lb=1.318+6*np.maximum(0,X-.08)**2
d+=w*F*(.0035*S(lb-.004,lb+.02,y)*S(1.47,1.40,y)*S(.006,.03,X)*S(.165,.12,X)-.0022*g(y-lb+.008,.009)*S(.015,.04,X)*S(.15,.11,X)-.0014*g(X,.007)*S(1.32,1.36,y)*S(1.48,1.44,y))
ab=np.max([B(y,r,.035) for r in(1.075,1.142,1.210,1.275)],0)*B(X,.036,.034);d+=w*F*(.0036*ab-.0022*g(X,.006)*S(1.05,1.08,y)*S(1.32,1.29,y)-.0020*g(X-(.074+.05*(y-1.18)),.010)*S(1.05,1.08,y)*S(1.31,1.28,y))
u=y+(Z-.03)*.9;d+=w*.0020*np.sin((u-1.19)*np.pi/.0175)*S(.105,.128,X)*S(-.045,-.01,Z)*S(.085,.05,Z)*S(1.185,1.205,y)*S(1.335,1.315,y)
d-=w*F*.0030*g(sg((.150,1.085),(.075,1.0)),.010);d-=w*F*.0018*g(sg((.128,1.468),(.172,1.395)),.010);d+=w*F*(.0028*g(y-(1.476+.1*X),.008)*B(X,.08,.08)-.0022*g(y-(1.456+.1*X),.009)*B(X,.08,.08))
# espalda: columna, erectores, trapecio, escápula, dorsal
d+=w*K*(-.0036*g(X,.011)*S(1.0,1.05,y)*S(1.52,1.46,y)+.0050*B(X,.034,.028)*B(y,1.11,.15)-.0020*g(X-.068,.011)*B(y,1.12,.10))
tw=.012+.42*np.maximum(0,y-1.255);d+=w*K*(.0030*S(tw+.008,tw-.014,X)*S(1.255,1.31,y)*S(1.53,1.47,y)-.0022*g(X-tw,.009)*S(1.27,1.31,y)*S(1.46,1.42,y)+.0045*g(np.hypot(X-.118,y-1.408),.034)-.0030*g(sg((.082,1.372),(.158,1.345)),.010)-.0022*g(sg((.050,1.10),(.128,1.225)),.011))
# brazo: cabezas del deltoides, bíceps y tríceps separados, antebrazo
vv=.135-1.1*abs(Z);a=br*cierre*S(-.05,.0,t)
d+=a*(-.0034*g(t-vv-.018,.013)*S(-.02,.02,o)-.0014*(g(Z-.019,.007)+g(Z+.019,.007))*B(t,.06,.06)*S(.01,.035,o)+.0045*B(t,.195,.07)*F+.0040*B(t,.150,.09)*K*(g(o-.022,.017)+g(o+.026,.017))-.0032*B(t,.245,.045)*K*g(o,.016)-.0030*B(t,.19,.09)*g(Z-.001,.010)
 +.0030*B(t,.35,.07)*S(-.015,.02,Z)*S(-.01,.03,o)-.0020*B(t,.375,.095)*(g(o-.003,.0075)*F+g(o-.012,.0075)*K)+.0060*g(t-.292,.018)*g(o+.004,.018)*K-.0024*g(t-.285,.022)*(g(o-.030,.010)+g(o+.032,.010))*K)
# pierna
p=piel*(y<.72)*(X<.3)*cierre
d+=p*(.0040*g(np.hypot(X-.098,y-.560),.032)*F+.0034*g(np.hypot(X-.172,y-.592),.038)*F-.0020*(g(X-.112,.008)+g(X-.156,.008))*B(y,.59,.06)*F+.0034*g(np.hypot(X-.135,y-.503),.021)*F-.0026*(g(np.hypot(X-.106,y-.486),.014)+g(np.hypot(X-.164,y-.486),.014))*F+.0045*(g(np.hypot(X-.110,y-.375),.045)+g(np.hypot(X-.185,y-.392),.04))*K-.0030*g(X-.148,.008)*B(y,.375,.08)*K-.0022*(g(sg((.095,.305),(.148,.275)),.010)+g(sg((.148,.275),(.195,.325)),.010))*K-.0012*g(X-.150,.006)*B(y,.31,.14)*F)
d=suave(d,1)*piel
cam={'atl':D['atletico'],'mus':D['musculo']-D['atletico'],'del':D['delgado']-D['atletico'],'gra':D['grasa']-D['atletico']}
np.savez(OUT+'/final.npz',P0=P0,T0=T0,PT=PT,D_atletico=D['atletico']+n*d[:,None],D_musculo=D['musculo']+n*d[:,None]*1.15,D_delgado=D['delgado']+n*d[:,None],D_grasa=D['grasa']+n*d[:,None]*.2)
def emp(a,paso):
    v=np.round(a/paso).astype(int);v=np.diff(np.concatenate([np.zeros((1,v.shape[1]),int),v]),axis=0).T.ravel();return (v&255).astype('u1').tobytes()+((v>>8)&255).astype('u1').tobytes()
raw=emp(cam['atl'],.00015)+b''.join(emp(cam[k],.00025) for k in('mus','del','gra'))+emp(d[:,None],.00006)
open(OUT+'/cuerpo.b64','w').write(base64.b64encode(raw).decode());import gzip;print('KB',len(raw)//1000,'gz',len(gzip.compress(base64.b64encode(raw)))//1000,'def mm',d.min()*1000,d.max()*1000)
