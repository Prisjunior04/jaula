# Lleva la piel fotográfica libre (CC0, MakeHuman) a la malla del juego: color por vértice y una muestra de poros repetible
# uso: python piel.py <mh> <pieles> <carpeta cuerpo> <cabeza.json> <salida>
import sys,json,io,base64,numpy as np,bpy
from PIL import Image,ImageFilter
from mathutils.bvhtree import BVHTree
MH,SK,CU,CJ,OUT=sys.argv[1:6]
Vt=[];V=[];F=[];FU=[];g=''
for l in open(MH+'/base.obj'):
    q=l.split()
    if not q:continue
    if q[0]=='v':V.append([float(x) for x in q[1:4]])
    elif q[0]=='vt':Vt.append([float(x) for x in q[1:3]])
    elif q[0]=='g':g=q[1]
    elif q[0]=='f' and g=='body':
        a=[x.split('/') for x in q[1:]];F.append([int(x[0])-1 for x in a]);FU.append([int(x[1])-1 for x in a])
V=np.array(V);Vt=np.array(Vt)
ims={k:np.asarray(Image.open(f'{SK}/{k}_lightskinned_male_diffuse.png').convert('RGB').filter(ImageFilter.GaussianBlur(3)),float)/255 for k in('young','old')}
lin=lambda c:c**2.2
def tex(uv,mez):
    h=2047;x=np.clip((uv[:,0]*h).round().astype(int),0,h);y=np.clip(((1-uv[:,1])*h).round().astype(int),0,h)
    return lin(ims['young'][y,x])*(1-mez)+lin(ims['old'][y,x])*mez
def subd(P,sub,caras,uvs):
    u=np.unique(np.concatenate(caras));ix={a:i for i,a in enumerate(u)};m=bpy.data.meshes.new('m');m.from_pydata(P[u].tolist(),[],[[ix[i] for i in f] for f in caras])
    l=m.uv_layers.new(name='uv');l.data.foreach_set('uv',Vt[np.concatenate(uvs)].ravel());o=bpy.data.objects.new('m',m);bpy.context.scene.collection.objects.link(o)
    s=o.modifiers.new('s','SUBSURF');s.levels=s.render_levels=sub;s.boundary_smooth='PRESERVE_CORNERS';e=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()));e.calc_loop_triangles()
    n=len(e.loops);uv=np.empty(n*2);e.uv_layers[0].data.foreach_get('uv',uv);T=np.empty(len(e.loop_triangles)*3,int);e.loop_triangles.foreach_get('vertices',T);L=np.empty(len(T),int);e.loop_triangles.foreach_get('loops',L)
    p=np.empty(len(e.vertices)*3);e.vertices.foreach_get('co',p);return p.reshape(-1,3),T.reshape(-1,3),uv.reshape(-1,2),L.reshape(-1,3)
def cerca(P,Q,T,uv,L):
    b=BVHTree.FromPolygons(Q.tolist(),T.tolist());r=np.zeros((len(P),2))
    for i,p in enumerate(P):
        c,n,k,d=b.find_nearest(p.tolist());a,b1,c1=Q[T[k]];v0,v1,v2=b1-a,c1-a,np.array(c)-a;M=np.array([[v0@v0,v0@v1],[v0@v1,v1@v1]]);D=np.linalg.det(M)
        s,t=np.linalg.solve(M,[v2@v0,v2@v1]) if D>1e-18 else(0,0);s,t=np.clip([s,t],0,1);r[i]=uv[L[k][0]]*(1-s-t)+uv[L[k][1]]*s+uv[L[k][2]]*t
    return r
bpy.ops.wm.read_factory_settings(use_empty=True)
z=np.load(CU+'/cuerpo.npz');Q,T=z['Q_atletico'],z['T_atletico'];_,T2,uv,L=subd(V,2,F,FU);assert(T2==T).all()
C=z['P0']+z['D_atletico'];PT=z['PT'];R=z['R'];c=tex(cerca(C,Q,T,uv,L),.45);med=np.median(c[(PT==0)],0);r=c/med
manos=(PT==2)|(PT==4)|(PT==8);r[manos]=1
# manos y pies: nudillos más rojos y claros, pliegues oscuros, según la curvatura del modelo
T0=z['T0'];E=np.unique(np.sort(np.concatenate([T0[:,[0,1]],T0[:,[1,2]],T0[:,[2,0]]]),1),axis=0);P0=z['P0'];s_=P0.copy();gr=np.bincount(E.ravel(),minlength=len(P0))[:,None]
for _ in range(10):
    q=np.zeros_like(s_);np.add.at(q,E[:,0],s_[E[:,1]]);np.add.at(q,E[:,1],s_[E[:,0]]);s_=.5*s_+.5*q/np.maximum(gr,1)
nn=np.zeros_like(P0);fn=np.cross(P0[T0[:,1]]-P0[T0[:,0]],P0[T0[:,2]]-P0[T0[:,0]])
for k in range(3):np.add.at(nn,T0[:,k],fn)
nn/=np.maximum(np.linalg.norm(nn,axis=1,keepdims=True),1e-12);cu_=np.clip(((P0-s_)*nn).sum(1)/.0012,-1,1);mp=((PT==2)|(PT==3))[:,None]
r=np.where(mp,r*(1+np.maximum(cu_,0)[:,None]*np.array([.10,-.10,-.10])+np.minimum(cu_,0)[:,None]*np.array([.16,.30,.30])),r)
# uñas de los pies: punta de cada dedo (máximos de z) y cara superior
pie=np.where((PT==3)&(P0[:,1]<.05)&(P0[:,2]>.08))[0];tips=[]
for i in pie[np.argsort(-P0[pie,2])]:
    e=P0[pie];q=np.hypot(e[:,0]-P0[i,0],(e[:,1]-P0[i,1])*.3)<.0065
    if P0[i,2]>=e[q,2].max()-1e-9 and all(abs(P0[i,0]-P0[t_,0])>.010 for t_ in tips):tips.append(i)
tips=sorted(tips,key=lambda i:P0[i,0])[:5];print('dedos',[(P0[i]*1000).round().tolist() for i in tips]);una=np.zeros(len(P0))
for k,i in enumerate(tips):
    w=.0085 if k==0 else .0050;q=P0[pie]-P0[i];una[pie]=np.maximum(una[pie],np.clip(1.6-1.6*np.sqrt((q[:,0]/w)**2+((q[:,2]+w*.95)/(w*1.05))**2),0,1)*np.clip((nn[pie,1]-.35)/.3,0,1))
r=r*(1-una[:,None])+una[:,None]*np.array([1.22,1.12,1.08])
# sin pezones en la espalda ni vello del casquete: se limita el rango
lu=r.mean(1,keepdims=True);r=lu.clip(.62,1.35)*(r/lu).clip(.80,1.25)
j=json.load(open(CJ));P=np.array(j['P']);Rh=np.array(j['R']);ok=Rh[:,2]<5
# cabeza: misma forma base que cabeza.py, buscando por referencia normalizada
B=np.array(j['base']);k=[i for i,f in enumerate(F) if B[f][:,1].min()>1.50 and abs(B[f][:,0]).max()<.13];Qh,Th,uh,Lh=subd(B,1,[F[i] for i in k],[FU[i] for i in k]);pu=cerca(P,Qh,Th,uh,Lh);h=tex(pu,.4);cara=ok&(P[:,2]>.05)&(P[:,1]>1.645)&(P[:,1]<1.73)&(abs(P[:,0])>.012);mh=np.median(h[cara],0);h=h/mh;pelo=np.clip((P[:,1]-1.70-.05*np.clip(P[:,2]/.09,0,1))/.03,0,1);pelo=np.maximum(pelo,np.clip((.02-P[:,2])/.02,0,1)*np.clip((P[:,1]-1.62)/.03,0,1));h=h*(1-pelo[:,None])+pelo[:,None]
lu=h.mean(1,keepdims=True);q=(h/lu).clip(.6,1.6);zc=ok&(P[:,2]>.05)&(P[:,1]>1.70)&(P[:,1]<1.72);q=(q/np.median(q[zc],0))**.75;zc2=ok&(P[:,2]>.05)&(P[:,1]>1.70)&(P[:,1]<1.72);h=(lu/np.median(lu[zc2])).clip(.55,1.25)*q;cuello=np.clip((1.60-P[:,1])/.05,0,1)[:,None];h=h*(1-cuello)+cuello;h[~ok]=1
cu=np.clip((R[:,1]-1.44)/.06,0,1)[:,None]*(abs(R[:,0])<.16)[:,None];r=r*(1-cu)+cu
raw=np.clip(np.round(r*128),0,255).astype('u1').T.tobytes()+np.clip(np.round(h*128),0,255).astype('u1').T.tobytes()
# poros: zona limpia de la foto, sin variación grande, cerrada para repetirse
im=np.asarray(Image.open(f'{SK}/old_lightskinned_male_diffuse.png').convert('L'),float);t=im[700:956+64,900:1156+64]
lo=np.asarray(Image.fromarray(t.astype('u1')).filter(ImageFilter.GaussianBlur(9)),float);d=t-lo;w=np.linspace(0,1,64);d[:,:64]=d[:,:64]*w+d[:,256:]*(1-w);d=d[:,:256];d[:64]=d[:64]*w[:,None]+d[256:]*(1-w[:,None]);d=d[:256];d/=d.std()
b=io.BytesIO();Image.fromarray(np.clip(128+d*34,0,255).astype('u1')).save(b,'JPEG',quality=82)
open(OUT+'/piel.b64','w').write(base64.b64encode(raw).decode());open(OUT+'/poros.b64','w').write(base64.b64encode(b.getvalue()).decode());print('KB',len(raw)//1000,len(b.getvalue())//1000,r.std(0),h.std(0))
