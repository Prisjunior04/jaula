// ---------- RETO DEL DÍA
// Cada fecha tiene su propia pelea con una condición. Sale solo de la fecha del teléfono: no usa internet.
// La pelea es una normal (mismo daño, mismos controles) con CF.k=='d'. index.html avisa de tres cosas:
//   RETO.golpe(peleador, golpe) al lanzar · RETO.caida(quién) en cada caída · RETO.fin(ganaste, cómo) en la tarjeta final
// index.html crea window.RETO con creaReto(J). J trae lo que hace falta del juego; lo que cambia durante la partida
// (J.sv, J.CF, J.F, J.asalto, J.reloj) se lee siempre desde J.
// Guardado en sv.reto (dentro de jaula1, viaja con el respaldo): d último día cumplido, n racha, m mejor racha, t total.
// Los textos se escriben en español; el inglés está en idioma/en.js.

window.creaReto=J=>{
const{$,audio,wipe,home,start,rv,mine,save,pgOpen,sgRow,big,stats,VEN,KC,tnO,tnS,tnAdd}=J;

// Los retos. riv: rivales posibles (0 el más fácil, 5 el campeón) · r asaltos · s segundos por asalto · hp energía inicial
// ok(j): ¿cumplido? j = {gano, ko, F0, F1, x} con x lo anotado durante la pelea
const RETOS=[
 {n:'Solo rectos',d:'Gana lanzando solo jabs y directos. Un gancho o un uppercut anula el reto.',riv:[0,1,2],r:3,s:90,ok:j=>j.gano&&!j.x.curvo},
 {n:'De pie',d:'Termina un asalto completo sin caer a la lona.',riv:[2,3,4,5],r:1,s:90,ok:j=>!j.F0.kd},
 {n:'Contrarreloj',d:'Gana por nocaut en menos de 45 segundos.',riv:[0,1],r:1,s:45,ok:j=>j.gano&&j.ko},
 {n:'A media máquina',d:'Empiezas con la mitad de la energía. Gana la pelea.',riv:[0,1,2],r:3,s:90,hp:50,ok:j=>j.gano},
 {n:'Salida explosiva',d:'Manda a tu rival a la lona en los primeros 30 segundos.',riv:[0,1,2],r:1,s:90,ok:j=>j.x.caida<=30},
 {n:'Solo curvos',d:'Gana lanzando solo ganchos y uppercuts. Un jab o un directo anula el reto.',riv:[0,1,2],r:3,s:90,ok:j=>j.gano&&!j.x.recto},
 {n:'Intocable',d:'Gana la pelea sin caer ni una vez.',riv:[1,2,3],r:3,s:90,ok:j=>j.gano&&!j.F0.kd},
 {n:'Manos certeras',d:'Conecta 50 golpes en un asalto.',riv:[2,3,4],r:1,s:90,ok:j=>j.F0.lan>=50}];
// monedas según los días seguidos (el último valor se mantiene) y colores exclusivos, que no se compran
const RETO_MON=[150,175,200,225,250,300,400];
const RETO_PRE=[{v:27,si:R=>R.n>=7,t:'7 días seguidos'},{v:28,si:R=>R.t>=30,t:'30 retos cumplidos'}];

// ---------- fecha, racha y pelea de hoy
const retoHoy=()=>{const d=new Date();return Math.round(Date.UTC(d.getFullYear(),d.getMonth(),d.getDate())/864e5)};
function retoS(){const R=J.sv.reto,h=retoHoy(),q=R&&typeof R=='object'?{d:R.d|0,n:R.n|0,m:R.m|0,t:R.t|0}:{d:0,n:0,m:0,t:0};
 if(q.d>h+1){q.d=0;q.n=0} // el reloj estuvo adelantado: no deja el reto bloqueado
 return q}
const retoYa=(R=retoS(),h=retoHoy())=>R.d>=h,                     // el de hoy ya está cumplido
 retoRacha=(R=retoS(),h=retoHoy())=>R.d>=h-1?R.n:0,               // si se saltó un día, vuelve a cero
 retoMon=n=>RETO_MON[Math.min(n,RETO_MON.length)-1];
function retoDe(h){const c=Math.floor(h/8),q=RETOS[h*3%8];return{...q,h,rival:q.riv[(h+c)%q.riv.length],v:[0,1,2,3,4][(h*2+c)%5]}}

// ---------- pantalla
function retoOpen(){const h=retoHoy(),q=retoDe(h),R=retoS(),ya=retoYa(R,h),n=retoRacha(R,h),pr=ya?n:n+1,b=rv(q.rival);
 const dias=Math.min(7,ya?n:n+1),puntos=Array.from({length:7},(_,i)=>`<i class="${i<Math.min(n,7)?'si':i==dias-1?'hoy':''}"></i>`).join('');
 pgOpen('Reto del día',`<div class="rtC"><small>${ya?'Cumplido':'Reto de hoy'}</small><b>${q.n}</b><p>${q.d}</p></div>
<div class="row"><button class="b p" data-g="ir">${ya?'Jugar otra vez':'Pelear'}</button></div>
${ya?'<p>Mañana hay un reto nuevo.</p>':''}
<div class="rtR" aria-hidden="true">${puntos}</div>`
 +sgRow('$',ya?'Premio cobrado':'Premio',ya?'Vuelve mañana para seguir la racha.':'Cuanto más larga la racha, mejor el premio.',`${retoMon(pr)} monedas`)
 +sgRow('✕','Rival',b.n,VEN[q.v][0])
 +`<div class="sec">Colores exclusivos</div>`
 +RETO_PRE.map(p=>{const on=tnO('c',p.v);return`<div class="rk ${on?'':'lk'}"><b><i class="rtM" style="background:${KC[p.v][1]}"></i></b><div><b>${KC[p.v][0]}</b><small>${p.t}</small></div><i>${on?'Tuyo':'No se vende'}</i></div>`}).join('')
 +big([[n,'días seguidos'],[Math.max(R.m,n),'mejor racha'],[R.t,'retos cumplidos']]),home,{ir:()=>retoStart(q)})}

// tarjeta del menú principal
function retoMenu(){const e=$('bRet');if(!e)return;const q=retoDe(retoHoy()),ya=retoYa();e.classList.toggle('ya',ya);e.innerHTML=`<small>Reto del día</small><b>${ya?'Cumplido':q.n}</b>`;e.onclick=()=>{audio();wipe();retoOpen()}}

// ---------- pelea
function retoStart(q){start(q.rival,false,{k:'d',a:mine(),b:rv(q.rival),r:q.r,s:q.s,q,x:{caida:1e9}});if(q.hp)J.F[0].hp=q.hp}
function retoGolpe(f,k){if(f!==J.F[0])return;if(k=='jab'||k=='cross')J.CF.x.recto=1;else if(k=='hook'||k=='upper')J.CF.x.curvo=1}
function retoCaida(f){if(f===J.F[1])J.CF.x.caida=Math.min(J.CF.x.caida,(J.asalto-1)*J.CF.s+J.CF.s-J.reloj)}
function retoFin(gano,como){const f=J.CF,q=f.q,ok=q.ok({gano,ko:como!='Decisión',F0:J.F[0],F1:J.F[1],x:f.x}),R=retoS();
 let t=q.d,nuevo=[];
 if(ok&&R.d<q.h){R.n=R.d==q.h-1?R.n+1:1;R.d=q.h;R.t++;R.m=Math.max(R.m,R.n);const m=retoMon(R.n),T=tnS();T.c+=m;J.sv.reto=R;
  for(const p of RETO_PRE)if(p.si(R)&&!tnO('c',p.v)){tnAdd(T,'c',p.v);nuevo.push(p.v)}
  save();t=`Premio: ${m} monedas. ${R.n==1?'Vuelve mañana para empezar una racha.':`Llevas ${R.n} días seguidos.`}`}
 else if(ok)t='Ya habías cobrado el premio de este reto.';
 $('hud').hidden=true;$('card').hidden=false;$('ct').textContent=ok?'¡Reto cumplido!':'Reto no cumplido';
 $('cp').innerHTML=`<span>${t}</span>`+nuevo.map(v=>`<span class="rtN"><i class="rtM" style="background:${KC[v][1]}"></i><span>Color exclusivo desbloqueado: ${KC[v][0]}</span></span>`).join('');stats();
 $('cb').innerHTML=`<button class="b p" id="cA">${ok?'Seguir':'Intentar otra vez'}</button><button class="b" id="cB">Menú</button>`;
 $('cA').onclick=()=>ok?retoOpen():retoStart(q);$('cB').onclick=home}
return{menu:retoMenu,abrir:retoOpen,golpe:retoGolpe,caida:retoCaida,fin:retoFin,de:retoDe,hoy:retoHoy}};
