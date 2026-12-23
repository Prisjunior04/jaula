# Cuerpo anatómico (base libre CC0 de MakeHuman) llevado a los huesos y a la malla del juego.
# uso: python cuerpo.py <carpeta mh> <mesh.json> <salida>
import sys,json,numpy as np,bpy
import scipy.sparse as sp,scipy.sparse.linalg as sl
from mathutils.bvhtree import BVHTree
MH,ME,OUT=sys.argv[1:4]
S=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
V=[];F=[];G={};g=None
for l in open(MH+'/base.obj'):
    q=l.split()
    if not q: continue
    if q[0]=='v':V.append([float(x) for x in q[1:4]])
    elif q[0]=='g':g=q[1]
    elif q[0]=='f':
        f=[int(x.split('/')[0])-1 for x in q[1:]];G.setdefault(g,set()).update(f)
        if g=='body':F.append(f)
V=np.array(V);n0=len(V)
def tg(n):
    a=np.zeros((n0,3))
    for l in open(f'{MH}/{n}.target'):
        if l[0]!='#' and l.strip():q=l.split();a[int(q[0])]=[float(x) for x in q[1:4]]
    return a
U=lambda a,b:tg(f'universal-male-young-{a}-{b}')
lr=lambda n:tg('l-'+n)+tg('r-'+n)
cau=tg('caucasian');ide=tg('male-young-maxmuscle-averageweight-idealproportions')
AA,MA,AT,AF,MF=U('averagemuscle','averageweight'),U('maxmuscle','averageweight'),U('averagemuscle','minweight'),U('averagemuscle','maxweight'),U('maxmuscle','maxweight')
at=.35*AA+.65*MA+cau+.6*ide
FORM={'atletico':at+.35*tg('torso-vshape-incr')+.3*tg('torso-muscle-dorsi-incr')+.25*tg('torso-muscle-pectoral-incr'),
 'musculo':.35*MA+.65*MF+cau+.6*ide+.6*tg('torso-vshape-incr')+.6*tg('torso-muscle-dorsi-incr')+.5*tg('torso-muscle-pectoral-incr')+.5*lr('upperarm-shoulder-muscle-incr')+.35*lr('upperarm-muscle-incr'),
 'delgado':.35*AA+.65*U('maxmuscle','minweight')+cau+.6*ide,
 'grasa':AF+cau+.6*ide+.45*tg('stomach-pregnant-incr')}
# pesos por zona
W=json.load(open(MH+'/w.mhw'))['weights'];Z=['tronco','brL','anL','maL','muL','piL','peL','brR','anR','maR','muR','piR','peR','clL','clR'];w=np.zeros((n0,len(Z)))
for k,v in W.items():
    b,s=(k[:-2],k[-1]) if k[-2:] in('.L','.R') else(k,'');z='tronco'
    if s:
        for p,t in(('clavicle','cl'),('shoulder01','cl'),('upperarm','br'),('lowerarm','an'),('wrist','ma'),('metacarpal','ma'),('finger','ma'),('upperleg','mu'),('lowerleg','pi'),('foot','pe'),('toe','pe')):
            if b.startswith(p): z=t+s;break
    j=Z.index(z)
    for i,x in v: w[int(i),j]+=x
w/=np.maximum(w.sum(1,keepdims=True),1e-9);w[w.sum(1)==0,0]=1
q_=.7071;SH=np.array([.2,1.44,0]);EL=np.array([.2+.29*q_,1.44-.29*q_,0]);WR=np.array([.2+.55*q_,1.44-.55*q_,0]);HP=np.array([.1,.94,0]);KN=np.array([.13,.5,.01]);AN=np.array([.15,.09,-.02])
def rot(a,b):
    a=a/np.linalg.norm(a);b=b/np.linalg.norm(b);v=np.cross(a,b);c=a@b;K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]);return np.eye(3)+K+K@K/(1+c)
def posar(t):
    v=V+t;B=sorted(G['body']);suelo=v[B,1].min();k=.1023;v=(v-[0,suelo,0])*k
    J=lambda n:v[sorted(G['joint-'+n])].mean(0)
    # altura del tronco: cadera y hombros donde los tiene el juego
    y0,y1=J('l-upper-leg')[1],J('l-shoulder')[1];M=[None]*len(Z)
    esc=(SH[1]-HP[1])/(y1-y0);zt=(J('l-shoulder')[2]+J('l-upper-leg')[2])/2
    M[0]=(np.diag([1,esc,1]),np.array([0,HP[1]-y0*esc,-zt]))
    for s,g_ in(('L',1),('R',-1)):
        m=np.array([g_,1,1]);l=s.lower()+'-'
        def hueso(a,b,A,B_):
            d=b-a;D=(B_-A)*m;R=rot(d,D);u=d/np.linalg.norm(d);e=np.linalg.norm(D)/np.linalg.norm(d);X=R@(np.eye(3)+(e-1)*np.outer(u,u));return X,A*m-X@a
        M[Z.index('br'+s)]=hueso(J(l+'shoulder'),J(l+'elbow'),SH,EL);M[Z.index('an'+s)]=hueso(J(l+'elbow'),J(l+'hand'),EL,WR);M[Z.index('ma'+s)]=M[Z.index('an'+s)]
        M[Z.index('mu'+s)]=hueso(J(l+'upper-leg'),J(l+'knee'),HP,KN);M[Z.index('pi'+s)]=hueso(J(l+'knee'),J(l+'ankle'),KN,AN)
        M[Z.index('pe'+s)]=(np.eye(3),AN*m-J(l+'ankle'));M[Z.index('cl'+s)]=(M[0][0],SH*m-M[0][0]@J(l+'shoulder'))
    return sum(w[:,j:j+1]*(v@M[j][0].T+M[j][1]) for j in range(len(Z)))
def malla(v,sub=2):
    m=bpy.data.meshes.new('m');u=sorted(G['body']);ix={a:i for i,a in enumerate(u)};m.from_pydata(v[u].tolist(),[],[[ix[i] for i in f] for f in F]);o=bpy.data.objects.new('m',m);bpy.context.scene.collection.objects.link(o)
    s=o.modifiers.new('s','SUBSURF');s.levels=s.render_levels=sub;e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    P=np.empty(len(e.vertices)*3);e.vertices.foreach_get('co',P);e.calc_loop_triangles();T=np.empty(len(e.loop_triangles)*3,int);e.loop_triangles.foreach_get('vertices',T);return P.reshape(-1,3),T.reshape(-1,3)
bpy.ops.wm.read_factory_settings(use_empty=True)
d=json.load(open(ME));H=len(d['PTS'])//2;P0=np.array(d['P']).reshape(-1,3)[:H];N0=np.array(d['N']).reshape(-1,3)[:H];R=np.array(d['RP']).reshape(-1,3)[:H];PT=np.array(d['PTS'])[:H];T0=np.array(d['IDX']).reshape(-1,3);T0=T0[(T0<H).all(1)]
# vecinos: por triángulos y por puntos coincidentes (costuras)
E=np.concatenate([T0[:,[0,1]],T0[:,[1,2]],T0[:,[2,0]]]);E=np.unique(np.sort(E,1),axis=0)
_,inv=np.unique(np.round(R,4),axis=0,return_inverse=True);inv=inv.ravel();o=np.argsort(inv,kind='stable');co=o[:-1][inv[o][:-1]==inv[o][1:]],o[1:][inv[o][:-1]==inv[o][1:]]
def lap(E,we):
    n=H;A=sp.coo_matrix((np.r_[we,we],(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(n,n)).tocsr();return sp.diags(np.asarray(A.sum(1)).ravel())-A
tela=(PT==4)|(PT==8);L=lap(E,np.ones(len(E)))+lap(np.c_[co],np.full(len(co[0]),30.))
X=R[:,0];y=R[:,1];t=(X-.2)*q_-(y-1.44)*q_;brazo=(X>.17)&(y>.9)
def nor(P):
    n=np.zeros_like(P);f=np.cross(P[T0[:,1]]-P[T0[:,0]],P[T0[:,2]]-P[T0[:,0]])
    for k in range(3):np.add.at(n,T0[:,k],f)
    s=np.zeros((inv.max()+1,3));np.add.at(s,inv,n);n=s[inv];return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
def ajustar(P,Q,TQ,lams):
    bv=BVHTree.FromPolygons(Q.tolist(),TQ.tolist());D=np.zeros_like(P);fijo=(PT==2)|(brazo&(t>.535))|(PT>4)&~tela|(y>1.62)
    for la in lams:
        C=P+D;n=nor(C);w_=np.zeros(H);Y=np.zeros_like(P)
        for i in range(H):
            if fijo[i]:w_[i]=40;Y[i]=P[i]-P[i]*0;Y[i]=P[i];continue
            if PT[i]==3 or y[i]>1.585:w_[i]=.02;Y[i]=P[i];continue
            c,nn,_,dd=bv.find_nearest(C[i].tolist())
            if c is None:continue
            c=np.array(c);nn=np.array(nn)
            if tela[i]:
                h=(C[i]-c)@nn;hol=.009 if PT[i]==4 else .004
                if h<hol and dd<.09:w_[i]=1.;Y[i]=c+nn*hol
                else:w_[i]=.05;Y[i]=P[i]
                continue
            co_=nn@n[i]
            if co_>.35 and dd<.10:w_[i]=co_*(.35 if y[i]<.17 else 1);Y[i]=c
        A=sp.diags(w_)+la*L+sp.identity(H)*1e-6
        for k in range(3):
            ww=w_.copy();A_=A
            if k==0:e=(X<1e-5);A_=A+sp.diags(e*1e3)
            D[:,k]=sl.cg(A_,ww*(Y[:,k]-P[:,k]),x0=D[:,k],rtol=2e-4,maxiter=250)[0]
    return D
if __name__=='__main__':
    import multiprocessing as mp,time
    qs={k:malla(posar(v)) for k,v in FORM.items()}
    global_=qs
    def f(k):a=time.time();r=ajustar(P0,*qs[k],[60,30,15,8,4,2,1,.6]);return k,r
    with mp.get_context('fork').Pool(4) as p:res=dict(p.map(f,FORM))
    np.savez(OUT+'/cuerpo.npz',P0=P0,R=R,PT=PT,T0=T0,**{'D_'+k:v for k,v in res.items()},**{'Q_'+k:v[0] for k,v in qs.items()},**{'T_'+k:v[1] for k,v in qs.items()})
    for k,v in res.items():print(k,'mm',(abs(v).max()*1000).round(),(np.linalg.norm(v[PT==0],axis=1).mean()*1000).round(1))
