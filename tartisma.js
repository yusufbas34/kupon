// Ajan tartışması. Yapay zekâ çalışmaz: konuşma, data/auto/dosya.json'daki ham maç verisi ve o anki Nesine oranıyla kurulur.
// index.html'deki S, M, say, yz, od, anlam, bloklar, bos, DES, KAR, ARA, pois tanımlarını kullanır.
const sy=x=>x==null?null:parseFloat(String(x).replace(",",".")),kac=(a,b)=>b?Math.round(100*a/b):0,trh=s=>new Date(s+"T12:00").toLocaleDateString("tr-TR",{day:"numeric",month:"short"}),bir=x=>say((Math.round(x*10)/10).toFixed(1)),
 gunFark=(a,b)=>Math.round((new Date(b.slice(0,10)+"T12:00")-new Date(a.slice(0,10)+"T12:00"))/864e5);
// Seçim -> (ev sahibi, deplasman, iy ev, iy dep) skorunda tutar mı; tanımıyorsa null. engine/kupon.py sonucla() ile aynı kurallar
function tutKural(p){let m;const u=(n,c,y)=>(n>c)===(y==="Üst");
 if(m=p.match(/^İY Korner (\d+,5) (Alt|Üst)/))return(h,a,ih,ia,k)=>k?u(k[0]+k[1],sy(m[1]),m[2]):null; // geçmiş maç listesinde korner yok: null döner
 if(m=p.match(/^Hnd \(([+-]?\d+(?:,\d)?)\) ([12])/)){const c=sy(m[1]);return(h,a)=>(h+c-a>0)===(m[2]==="1")}
 if(p.startsWith("İY ")){const f=tutKural(p.slice(3));return f&&((h,a,ih,ia)=>ih==null||ia==null?null:f(ih,ia))}
 if(m=p.match(/^(?:MS|ÇŞ) ([12X](?:-[12X])?)(?= |$)/)){const k=m[1].split("-");return(h,a)=>k.includes(h>a?"1":a>h?"2":"X")}
 if(m=p.match(/^KG (Var|Yok)/))return(h,a)=>(h>0&&a>0)===(m[1]==="Var");
 if(m=p.match(/^(Ev|Dep) (\d+,5) (Alt|Üst)/))return(h,a)=>u(m[1]==="Ev"?h:a,sy(m[2]),m[3]);
 if(m=p.match(/^(?:Toplam )?(\d+,5) (Alt|Üst)/))return(h,a)=>u(h+a,sy(m[1]),m[2]);return null}
// dosya.json yoksa kupondaki son 5 maçlık formdan aynı biçim
function formdan(i){const f=x=>((x&&x.last)||[]).map(m=>{const [a,y]=m.ft.split("-").map(Number),[ia,iy]=(m.ht||"").split("-").map(Number);return[m.d,/\(İ\)$/.test(m.opp)?1:0,m.opp.replace(/ \([İD]\)$/,""),a,y,isNaN(ia)?null:ia,isNaN(iy)?null:iy,""]});
 return i.form?{h:i.m.split(" – ")[0],a:i.m.split(" – ")[1],sp:1,gec:{h:f(i.form.h),a:f(i.form.a),ara:[]},az:true}:null}
const serit=L=>`<span class="srt" aria-hidden="true">${L.slice().reverse().map(x=>`<i class="${x?"t":"y"}"></i>`).join("")}</span>`,
 seritli=(ad,o,L)=>`<div class="sr"><span>${e(ad)}</span>${serit(L)}<b>${o}</b></div>`,skr=m=>`${m[1]?"":"dep. "}${m[2]} ${m[3]}-${m[4]} (${trh(m[0])})`;

// Korner seçiminde "son maçlar" gol yerine korner sayısıdır; kural da aynı biçimde işler
const kornerli=(i,F)=>/Korner/.test(i.p)&&F?{...F,g0:F.gec,gec:{h:(F.krn||{}).h||[],a:(F.krn||{}).a||[],ara:[]}}:F;
/** Seçimin tutma ihtimalini veren bütün ölçüler, tartışma ve Analiz penceresi aynısını kullanır. Piyasa iki sayılır, ötekiler bir.
 *  {L: [[ad, yüzde, ağırlık, açıklama]], ort} ; F: dosya.json maç kaydı, pm: varsa şu anki piyasa yüzdesi */
function olculer(i,F0,pm){const W=i.why||[],bul=q=>W.find(w=>q.test(w))||"",krn=/Korner/.test(i.p),F=kornerli(i,F0),t=tutKural(i.p.replace("Korner ","")),basket=F&&F.sp===2,L=[],ek=(ad,v,k,not)=>{if(v!=null&&!isNaN(v))L.push([ad,v,k,not||""])};
 ek("Piyasa",pm!=null?pm:sy(i.pm),2,"oran, site payı çıkınca");if(i.pl!=null)ek("iddaa·lab modeli",sy(i.pl),1);
 const mg=sy((bul(/^Geçmiş maç istatistiği/).match(/%([\d,]+)\.?$/)||[])[1]);if(mg!=null)ek(krn?"Korner hesabı":"Gol hesabı",mg,1,"son 20 maç ve lig ortalaması");
 else{const m=i.p.match(/^(Korner )?(\d+,5) (Alt|Üst)$/),g=((S.gun||{}).maclar||[]).find(x=>String(x.c)===String(i.code)),u=m&&g&&(g[m[1]?"korner":"gol"]||{}).ust,v=u&&u[m[2]];if(v!=null)ek("İstatistik sayfası",m[3]==="Üst"?v:100-v,1,"iki takımın birleşik yüzdesi")}
 for(const m of bul(/^Dış görüş/).matchAll(/([^,:]+) %([\d,]+)/g))ek(m[1].trim(),sy(m[2]),1);
 const T=F&&F.tablo;if(T&&!basket&&!krn&&T.h.p>4&&T.a.p>4&&t){const c=/^İY /.test(i.p)?.45:1,lh=(T.h.gf/T.h.p+T.a.ga/T.a.p)/2,la=(T.a.gf/T.a.p+T.h.ga/T.h.p)/2;let p=0,q=0;for(let x=0;x<9;x++)for(let y=0;y<9;y++){const w=pois(x,lh*c)*pois(y,la*c);q+=w;if(t(x,y,x,y))p+=w}ek("Bu sezonki goller",100*p/q,1,"puan durumundaki attığı ve yediği")}
 if(F&&t){const R=F.gec.h.map(m=>t(m[3],m[4],m[5],m[6])).concat(F.gec.a.map(m=>t(m[4],m[3],m[6],m[5]))).filter(x=>x!=null),k=R.filter(Boolean).length;if(R.length>=10)ek("Son maçlar",100*(k+2)/(R.length+4),1,`${k}/${R.length} tutardı, az maç payı düşüldü`)}
 const n=L.reduce((a,x)=>a+x[2],0);return{L,ort:n?L.reduce((a,x)=>a+x[1]*x[2],0)/n:null}}
/** İki takımın yüzdeleri yan yana (İstatistik sayfasındaki sütunların aynısı) */
function takimTablo(i,F){if(!F||!F.gec||!F.gec.h.length||!F.gec.a.length)return"";const basket=F.sp===2,G=[F.gec.h,F.gec.a],yb=(M,f)=>{const R=M.map(f).filter(x=>x!=null);return R.length?"%"+Math.round(100*R.filter(Boolean).length/R.length):"yok"},or=(M,q)=>bir(M.reduce((a,m)=>a+m[q],0)/M.length),
  R=[["Maç sayısı",...G.map(M=>M.length)],["Attığı",...G.map(M=>or(M,3))],["Yediği",...G.map(M=>or(M,4))],["Kazandığı",...G.map(M=>yb(M,m=>m[3]>m[4]))]];
 if(basket)R.push(["Toplam sayı",...G.map(M=>bir(M.reduce((a,m)=>a+m[3]+m[4],0)/M.length))]);
 else{for(const c of[1.5,2.5,3.5])R.push([say(c)+" üst",...G.map(M=>yb(M,m=>m[3]+m[4]>c))]);R.push(["Karşılıklı gol",...G.map(M=>yb(M,m=>m[3]>0&&m[4]>0))],["İlk yarıda gol",...G.map(M=>yb(M,m=>m[5]==null?null:m[5]+m[6]>0))])}
 const K=F.krn;if(K&&(K.h||[]).length&&(K.a||[]).length)R.push(["Korner, kullandığı",or(K.h,3),or(K.a,3)],["Korner, rakibin",or(K.h,4),or(K.a,4)]);
 return`<table class="tb"><tr><th>Son maçlar</th><th>${e(F.h)}</th><th>${e(F.a)}</th></tr>${R.map(r=>`<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join("")}</table>`}
/** Bugünkü maç için beklenen gol, korner, kart ve üst yüzdeleri */
function beklenen(i){const g=((S.gun||{}).maclar||[]).find(x=>String(x.c)===String(i.code)),A=g?[["gol","Gol"],["korner","Korner"],["sari","Sarı kart"]].filter(([k])=>g[k]):[];
 return A.length?`<h3>Bu maçta ne bekleniyor?</h3><table class="tb">${A.map(([k,ad])=>`<tr><td>${ad}</td><td>${bir(g[k].toplam)}</td><td>${Object.entries(g[k].ust||{}).map(([c,p])=>`${c} üst %${p}`).join(", ")}</td></tr>`).join("")}</table>`:""}
/** BSD: sakat ve cezalılar, ilk 11, hakem, son 10 maç ortalaması */
function kadroKutu(F){const B=F&&F.bsd;if(!B||!B.zaman)return"";const H=B.hakem,O=B.ort||{},T=[["h",F.h],["a",F.a]],sp=T.filter(([k])=>((B.surpriz||{})[k]||[]).length),x=(k,z)=>O[k]&&O[k][z]?bir(O[k][z][0]):"yok",sat=[["korner","Kendi kullandığı korner"],["sari","Sarı kart"],["xg","Beklenen gol (xG)"]].filter(([z])=>T.some(([k])=>O[k]&&O[k][z]));
 return`<h3>Kadro</h3>${T.map(([k,ad])=>`<p><b>${e(ad)}:</b> ${B.eksik[k].length?e(B.eksik[k].join(", ")):"bildirilen eksik yok"}</p>`).join("")}${B.on1.h.length&&B.on1.a.length?`<details${B.durum==="açıklandı"?" open":""}><summary>${B.durum==="açıklandı"?"İlk 11 açıklandı":"Tahmini ilk 11"}</summary>${sp.length?`<p class="uyari">Beklenip ilk 11'e girmeyenler: ${sp.map(([k,ad])=>`${e(ad)}: ${e(B.surpriz[k].join(", "))}`).join("; ")}</p>`:""}${T.map(([k,ad])=>`<p><b>${e(ad)}</b> ${e(B.dizilis[k]||"")}<br>${e(B.on1[k].join(", "))}</p>`).join("")}</details>`:""}${H?`<h3>Hakem</h3><p>${e(H.ad)}, ${H.mac} maçında ortalama ${bir(H.sari)} sarı kart, ${bir(H.faul)} faul, ${bir(H.gol)} gol.</p>`:""}${sat.length?`<h3>Son 10 maçın ortalaması</h3><table class="tb"><tr><th></th><th>${e(F.h)}</th><th>${e(F.a)}</th></tr>${sat.map(([z,ad])=>`<tr><td>${ad}</td><td>${x("h",z)}</td><td>${x("a",z)}</td></tr>`).join("")}</table>`:""}<p class="soft">Kaynak: <a href="https://sports.bzzoiro.com" rel="noopener">BSD</a>, ${saat(B.zaman)} itibarıyla. Kadro bilgisi güven yüzdesini değiştirmez.</p>`}
const basketMi=F=>F&&F.sp===2;
/** Son maçlar: sonuç rozeti, rakip, ilk yarı ve maç sonu skoru; ev: aralarındaki maçlarda skoru önce yazılan takım */
function macTablo(ad,M,f,ev){if(!M.length)return"";const s=m=>m[3]>m[4]?"g":m[3]<m[4]?"m":"b",n=x=>M.filter(m=>s(m)===x).length,B={g:["G","galibiyet"],b:["B","beraberlik"],m:["M","mağlubiyet"]};
 return`<div class="sm"><h4>${e(ad)}<small>${ev?e(ev)+": ":""}${n("g")} galibiyet, ${n("b")?n("b")+" beraberlik, ":""}${n("m")} mağlubiyet</small></h4><table><tr><th><span class="gz">Sonuç</span></th><th>${ev?"Tarih":"Rakip"}</th><th>İY</th><th>MS</th>${f?'<th><span class="gz">Seçim tutar mıydı</span></th>':""}</tr>${M.map(m=>{const v=f&&f(m),q=B[s(m)];return`<tr><td><b class="rz ${s(m)}" title="${q[1]}">${q[0]}</b></td><td>${ev?`${trh(m[0])} ${m[0].slice(0,4)}<small>${m[1]?"kendi sahasında":"deplasmanda"}</small>`:`${e(m[2])}<small>${trh(m[0])}, ${m[1]?"evinde":"deplasmanda"}${m[7]?", "+e(m[7]):""}</small>`}</td><td>${m[5]==null||m[6]==null?"yok":m[5]+"-"+m[6]}</td><td><b>${m[3]}-${m[4]}</b></td>${f?`<td>${v==null?"":v?'<b class="ok" title="tutardı">✓</b>':'<b class="no" title="yatardı">✗</b>'}</td>`:""}</tr>`}).join("")}</table></div>`}
/** Analiz penceresinin içi: tartışmayı beklemeden bütün sayılar ve ortak hesap */
function analizDetay(i,F){const o=F&&F.oran&&F.oran[i.p],h=hal(i),acik=h.res==="pending"&&!h.canli&&!h.ba,ko=acik&&o?o[0]:sy(i.o),Q=olculer(i,F,acik&&o?o[1]:null),ger=100/ko,V=Q.L.map(x=>x[1]),d=Q.ort-ger,T=F&&F.tablo,Y=yazdigi(i),kd=(i.why||[]).filter(w=>/^Kadro/.test(w)).pop(),R=F&&F.gec&&F.gec.ara||[],t=tutKural(i.p),sm=(ad,M,ev,ara)=>macTablo(ad,M.slice(0,ara?6:8),/Korner|:/.test(i.p)||!t?null:m=>ev?t(m[3],m[4],m[5],m[6]):t(m[4],m[3],m[6],m[5]),ara);
 return`<p class="on">${e(i.m)}</p><p>${e(i.p)}${anlam(i)?", "+e(anlam(i)):""}. Oran ${od(ko)}${ko!==sy(i.o)?` (kuponda ${e(i.o)})`:""}.</p>${Q.ort==null?'<p class="uyari">Bu seçim için hesaplanabilen sayı yok.</p>':`<div class="ozt"><b>%${bir(Q.ort)}</b><span>bütün sayılarla tutma ihtimali</span><b>%${bir(ger)}</b><span>${od(ko)} oranın istediği</span></div><p><b class="${d>=0?"ok":"no"}">${bir(Math.abs(d))} puan ${d>=0?"artıda":"eksik"}.</b> ${d>=0?"Sayılar bu orana değdiğini söylüyor, yine de küçük kal.":"Tutabilir, ama oran bu riske göre düşük."}${V.length>1?` Ölçüler %${bir(Math.min(...V))} ile %${bir(Math.max(...V))} arasında.`:""}${Math.abs(Q.ort-i.pr)>=5?` Kupona yazılan güven %${say(i.pr)} idi, bu hesap ${Q.ort>i.pr?"daha yüksek":"daha düşük"} çıktı.`:""}</p>
 <h3>Hesaba giren yüzdeler</h3><table class="tb">${Q.L.map(x=>`<tr><td>${e(x[0])}${x[3]?`<small>${e(x[3])}</small>`:""}</td><td>%${bir(x[1])}</td></tr>`).join("")}</table><p class="soft">Piyasa iki, ötekiler bir sayılarak ortalaması alınır.${/:/.test(i.p)?" Oyuncu seçiminde elimizde yalnızca piyasa var.":""}</p>`}
 ${beklenen(i)}${takimTablo(i,F)?`<h3>Takımların yüzdeleri</h3>${takimTablo(i,F)}`:""}${T?`<h3>Puan durumu</h3><p>${e(F.h)} ${T.h.r}., ${e(F.a)} ${T.a.r}. sırada (${T.n} takım).${T.h.gf!=null?` ${e(F.h)} ${T.h.p} maçta ${T.h.gf} attı, ${T.h.ga} yedi. ${e(F.a)} ${T.a.p} maçta ${T.a.gf} attı, ${T.a.ga} yedi.`:""}</p>`:""}
 ${kadroKutu(F)||(kd?`<h3>Kadro</h3><p>${e(kd.replace(/^Kadro[^:]*: ?/,""))}</p>`:"")}${Y.length?`<h3>Analizcinin notu</h3>${Y.map(w=>`<p>${e(w)}</p>`).join("")}`:""}
 ${F&&F.gec&&F.gec.h.length?`<details><summary>Son maçların skorları</summary>${sm(F.h,F.gec.h,1)}${sm(F.a,F.gec.a,0)}${sm("Aralarındaki maçlar",R,1,F.h)}<p class="soft">Skorda önce başlıktaki takımın${basketMi(F)?" sayısı":" golü"} yazar.${/Korner|:/.test(i.p)||!t?"":" ✓ olan maçta bugünkü seçim tutardı, ✗ olanda yatardı."}</p></details>`:""}
 ${acik?`<p><button class="ana" data-tr="${e(i.k||i.code)}">Ajanlar tartışsın</button></p>`:""}<p class="soft">Bu yüzdeler tahmindir, kupon değişmez. Kaybetmeyi göze alabileceğin kadarıyla oyna.</p>`}
/** Konuşma satırları: {k: kim, kime, t: metin, oy, ek: html} */
function konusma(i,g,bitti,F,Y){
 const krn=/Korner/.test(i.p),OL=olculer(i,F,g&&!g.sc&&!g.basladi?g.pm:null);F=kornerli(i,F);const L=[],N={};let son=false;const de=(k,t,o={})=>{L.push({k,t,...o,son:son||o.son||k==="veri"});if(o.oy)N[k]=o.oy};
 const W=i.why||[],bul=q=>W.find(w=>q.test(w))||"",O=sy(i.o),ko=g&&g.o?g.o:O,basa=100/ko,mg=sy((bul(/^Geçmiş maç istatistiği/).match(/%([\d,]+)\.?$/)||[])[1]),
  dg=[...bul(/^Dış görüş/).matchAll(/([^,:]+) %([\d,]+)/g)].map(m=>[m[1].trim(),sy(m[2])]),mdl=(i.pl!=null?[["iddaa·lab modeli",sy(i.pl)]]:[]).concat(mg!=null?[["gol hesabı",mg]]:[],dg),
  tut=tutKural(i.p.replace("Korner ","")),basket=F&&F.sp===2,gl=basket?"sayı":"gol",nm=anlam(i);
 // --- ham sayım
 const say1=(M,f)=>{const R=M.map(m=>[f(m),m]).filter(x=>x[0]!=null);return{n:R.length,k:R.filter(x=>x[0]).length,L:R.map(x=>x[0]),yat:R.filter(x=>!x[0]).map(x=>x[1])}},
  fh=m=>tut(m[3],m[4],m[5],m[6]),fa=m=>tut(m[4],m[3],m[6],m[5]),Z={n:0,k:0,L:[],yat:[]};
 let H=Z,A=Z,Hi=Z,Ad=Z,R=Z;if(F&&tut){H=say1(F.gec.h,fh);A=say1(F.gec.a,fa);Hi=say1(F.gec.h.filter(m=>m[1]),fh);Ad=say1(F.gec.a.filter(m=>!m[1]),fa);R=say1(F.gec.ara.slice(0,6),fh)}
 const T=F&&F.tablo,veriVar=H.n>=3&&A.n>=3,ist=[];
 // --- açılış ve oran
 de("sef",bitti?`${i.m} bitti, seçimimiz ${bitti.res==="won"?"tuttu":"yattı"}${bitti.skor?` (${bitti.skor})`:""}. Veri bize ne diyordu, bir daha bakalım.`:`${i.m} masada. Seçim: ${i.p}${nm?", "+nm:""}. Sabah ${yz(i.pr)} dedik. Kimse sabahki rakamı tekrar etmesin, veriyi masaya koyun.`);
 let yeni=null;
 if(!bitti){const iz=(F&&F.iz&&F.iz[i.p])||[],yer=g&&g.kay==="dosya"?`Senin tarayıcın iddaa.com'a ulaşamadı, ${saat(g.t)} itibarıyla sistemin çektiği Nesine oranını kullanıyorum. `:"";
  if(g&&g.sc)de("veri",`Maç başlamış, skor ${g.sc.ht.r}-${g.sc.at.r}. Bundan sonra sabahki oranla kıyas doğru olmaz, maç öncesi veriye bakıyoruz.`);
  else if(g&&g.basladi)de("veri",`Maç başladı, maç öncesi oran kapandı. Son gördüğüm oran ${od(g.o)}.`);
  else if(g&&g.o){const f=g.pm-i.pm;yeni=g.pm;de("veri",`${yer}Nesine oranı ${yer?"":"şu an "}${od(g.o)}, sabah ${i.o} idi. Sitenin payını çıkarınca piyasa ${yz(g.pm)} veriyor, sabah ${yz(i.pm)} idi. ${f>=1?"Para bizim tarafa gelmiş.":f<=-1?"Piyasa bizden uzaklaşmış.":"Belirgin bir hareket yok."}${iz.length>1?` Gün içinde ${iz.map(x=>`${saat(x[0])} ${od(x[1])}`).join(", ")}.`:""}`,{oy:f>=1?DES:f<=-1?KAR:ARA})}
  else de("veri",`Güncel oranı bulamadım, sabahki ${i.o} ile konuşuyoruz.`);
  if(i.xo){const x=sy(i.xo);de("veri",`Avrupa şirketlerinin ortalaması ${i.xo}. ${x>O*1.03?"Nesine aynı seçime daha az veriyor.":x<O*.97?"Nesine aynı seçime daha çok veriyor.":"Nesine ile aynı seviyede."}`)}}
 de("risk",`${od(ko)} oranda zarar etmemek için bu seçimin ${yz(basa)} tutması gerekir. 20 maçta ${bir(basa/5)} demek. Analizci, bunu gösteren verin var mı?`,{kime:"analizci"});
 // --- analizci araştırmacıyı sıkıştırır
 de("analizci",`${mdl.length?`Hazır hesapta ${mdl.map(([a,b])=>a+" "+yz(b)).join(", ")} var. ${mdl.length>1?"Yine de hesap":"Tek hesap"} yetmez.`:"Bu maçta hazır hesabım yok, sadece piyasaya bakarak konuşmam."} Araştırmacı, iki takımın son maçlarını tek tek getir. Bu seçim kaçında tutardı?`,{kime:"arastirmaci"});
 if(veriVar){
  de("arastirmaci",`Getirdim. ${F.h} son ${H.n} maçının ${H.k} tanesinde, ${F.a} son ${A.n} maçının ${A.k} tanesinde bu şartı sağladı.${F.az?" Bu maç için ayrıntılı dosya yok, elimde son 5 maç var.":""}`,{ek:`<div class="srk">${seritli(F.h,`${H.k}/${H.n}`,H.L)}${seritli(F.a,`${A.k}/${A.n}`,A.L)}</div><p class="soft">Soldan sağa eskiden yeniye. Yeşil tutardı, kırmızı yatardı.</p>`});
  ist.push([`${F.h} ${H.k}/${H.n}`,100*H.k/H.n],[`${F.a} ${A.k}/${A.n}`,100*A.k/A.n]);
  const b=(X,ad)=>{const s=X.L.slice(0,5),k=s.filter(Boolean).length;return X.n>=10?kac(k,5)-kac(X.k,X.n)<=-15?`${ad} son 5 maçta ${k}/5'e düşmüş, gidiş kötü.`:kac(k,5)-kac(X.k,X.n)>=15?`${ad} son 5 maçta ${k}/5, son dönemde daha iyi.`:"":""},sh=[];
  if(Hi.n>=4)sh.push(`${F.h} kendi evinde ${Hi.k}/${Hi.n}`);if(Ad.n>=4)sh.push(`${F.a} deplasmanda ${Ad.k}/${Ad.n}`);
  const y=[...H.yat.slice(0,2).map(m=>[F.h,m]),...A.yat.slice(0,2).map(m=>[F.a,m])];
  de("analizci",[sh.length?`Bugünkü sahaya göre ayırdım: ${sh.join(", ")}.`:"",b(H,F.h),b(A,F.a),y.length?"Yatan maçlara da baktım, son örnekler aşağıda.":"Son maçlarda hiç yatmamış, ama örnek küçük."].filter(Boolean).join(" "),y.length?{ek:`<ul class="yl">${y.map(([t,m])=>`<li>${e(t)}: ${e(skr(m))}</li>`).join("")}</ul>`}:{});
  if(!bitti){const o=(H.k+A.k)/(H.n+A.n)*100;de("risk",`İki takımı toplarsam ${H.k+A.k}/${H.n+A.n}, yani ${yz(o)}. Bana ${yz(basa)} lazım. ${o>=basa?"Sayı yetiyor ama son maçların rakibi bugünkü kadar güçlü müydü?":"Aradaki farkı ne kapatacak? Rakiplerin gücünü görmeden ikna olmam."}`,{kime:"arastirmaci"})}
 }else de("arastirmaci",`Bu maç için takım geçmişi alamadım${H.n+A.n?`, elimde yalnızca ${H.n+A.n} maç var`:""}. Uydurmam, bu boşluğu eksik yaz.`,{oy:ARA});
 // --- puan durumu
 if(T){const sz=t=>basket?`${t.w}-${t.l}, maç başı ${bir(t.pf/t.p)} attı, ${bir(t.pa/t.p)} yedi`:`${t.p} maçta ${t.w}G ${t.d}B ${t.l}M, ${t.gf} attı, ${t.ga} yedi`,fark=Math.abs(T.h.r-T.a.r);
  de("arastirmaci",`${T.lig}, ${T.n} takım. ${F.h} ${T.h.r}. sırada, ${F.a} ${T.a.r}. sırada.`,{ek:`<table class="tb"><tr><th>Takım</th><th>Sıra</th><th>Bu sezon</th></tr><tr><td>${e(F.h)}</td><td>${T.h.r}</td><td>${sz(T.h)}</td></tr><tr><td>${e(F.a)}</td><td>${T.a.r}</td><td>${sz(T.a)}</td></tr></table>`});
  if(basket&&T.h.p>4&&T.a.p>4){const d=(T.h.pf-T.h.pa)/T.h.p,q=(T.a.pf-T.a.pa)/T.a.p;de("analizci",`Maç başı farkta ${F.h} ${d>0?"+":""}${bir(d)}, ${F.a} ${q>0?"+":""}${bir(q)}. ${Math.abs(d-q)<3?"İki takım birbirine yakın, bu maç her iki yöne döner.":`${d>q?F.h:F.a} belirgin üstün.`}`)}
  else if(!basket&&!krn&&T.h.p>4&&T.a.p>4&&tut){const c=/^İY /.test(i.p)?.45:1,lh=(T.h.gf/T.h.p+T.a.ga/T.a.p)/2,la=(T.a.gf/T.a.p+T.h.ga/T.h.p)/2;let p=0,q=0;for(let x=0;x<9;x++)for(let y=0;y<9;y++){const w=pois(x,lh*c)*pois(y,la*c);q+=w;if(tut(x,y,x,y))p+=w}p=100*p/q;ist.push(["bu sezonki goller",p]);
   de("analizci",`Bu sezonki gollerden hesapladım: ${F.h} için ${bir(lh)}, ${F.a} için ${bir(la)} gol beklerim. Buna göre seçim ${yz(p)} tutar. ${fark>=T.n/2?"Sıralamada fark büyük, zayıf takım kapanabilir.":fark<=2?"Sıralamada yan yanalar, açık favori yok.":""}`)}}
 else if(veriVar)de("arastirmaci","Puan durumunu bulamadım; kupa maçı ya da farklı ligler olabilir. Rakip gücünü rakamla söyleyemem.",{oy:ARA});
 // --- kadro
 de("analizci","Kadro tarafı? Sakat, cezalı, dinlendirilen oyuncu var mı?",{kime:"arastirmaci"});
 const kd=(W.filter(w=>/^Kadro/.test(w)).pop()||"").replace(/^Kadro[^:]*: ?/,""),K=(bloklar().find(b=>b.kod===String(i.code))||{s:[]}).s.filter(x=>/^Eksik/i.test(x)&&!bos(x)),ap=((S.kay||{}).api_football||{}).durum||"";
 let bosluk=false;
 if(K.length){const sp=/doğrulanmadı|çelişkili|belirsiz/i.test(K.join(" "));de("arastirmaci",K.join(" "),sp?{oy:ARA}:{});
  de("analizci",sp?"Doğrulanmamış ya da çelişkili haberi hesaba katmam, güveni ona göre yükseltmem. Maçtan önce resmî listeye bakılmalı.":"Bunu not aldım. Hesaptaki geçmiş maçlar bu eksikleri bilmiyor, o yüzden sonucu olduğundan iyi gösterebilir.");bosluk=sp}
 else if(kd&&!/kontrol etmedi|kontrol edilmedi|bulunamadı/.test(kd))de("arastirmaci",kd);
 else{bosluk=true;de("arastirmaci",`${kd&&/arandı|bulunamadı/.test(kd)?"Sabah aradım, bu maça ait güncel haber bulamadım.":"Doğrulanmış haberim yok."} ${/bekliyor/.test(ap)&&!basket?"Sakat listesini veren API-Football'un anahtarı da henüz eklenmedi. ":""}${F&&F.kadro?"İlk 11 açıklandı ama eksikleri göstermiyor.":bitti||basket?"":"İlk 11 maça bir saat kala belli olur."}`,{oy:ARA})}
 // --- dinlenme
 if(F&&(F.g0||F.gec).h.length&&(F.g0||F.gec).a.length){const G0=F.g0||F.gec,g0=(F.bas||S.yayin.date),d=X=>gunFark(X[0][0],g0),s=X=>X.filter(m=>gunFark(m[0],g0)<=14).length,dh=d(G0.h),da=d(G0.a);
  if(bosluk&&!K.length)de("analizci","\"Bilmiyorum\" ile kapatamayız. En azından yorgunluğu söyle: son maçlarını ne zaman oynadılar?",{kime:"arastirmaci"});
  de("arastirmaci",`${F.h} son maçını ${dh} gün önce, ${F.a} ${da} gün önce oynadı.${F.az?"":` Son 14 günde ${s(G0.h)} ve ${s(G0.a)} maç yaptılar.`} ${Math.abs(dh-da)>=3?`${dh>da?F.h:F.a} daha dinlenmiş.`:Math.min(dh,da)<=(basket?1:3)?"Kısa arayla oynuyorlar, rotasyon olabilir.":"Dinlenmede belirgin fark yok."}`)}
 if(R.n)de("arastirmaci",`Aralarındaki son ${R.n} maçın ${R.k} tanesinde bu seçim tutardı.`,{ek:`<ul class="yl">${F.gec.ara.slice(0,R.n).map(m=>`<li>${trh(m[0])} ${m[0].slice(0,4)}: ${m[1]?`${e(F.h)} ${m[3]}-${m[4]} ${e(F.a)}`:`${e(F.a)} ${m[4]}-${m[3]} ${e(F.h)}`}</li>`).join("")}</ul>`});
 // --- analizci toplar
 const hep=OL.L,or=OL.ort,yr=W.filter(w=>/^Yorum: /.test(w)).pop();
 if(or!=null){const en=hep.reduce((a,b)=>b[1]<a[1]?b:a);de("analizci",`Topluyorum. ${hep.map(x=>`${x[0]} ${yz(x[1])}`).join(", ")}. Piyasayı iki sayınca ortalama ${yz(or)}, sabahki güven ${yz(i.pr)}. En zayıf halka ${en[0]}, ${yz(en[1])}. ${or>=i.pr?"Veri sabahki güveni taşıyor.":or<i.pr-5?"Veri sabahki güvenin belirgin altında, geri adım atıyorum.":"Veri sabahki güvene yakın ama altında."}${R.n>=4&&R.k/R.n<=.5?" Aralarındaki maçlar da beni rahatsız ediyor.":""}`,{oy:or>=i.pr?DES:or<i.pr-5?KAR:ARA})}
 else de("analizci","Hesap da geçmiş de yok. Bu maça oy vermiyorum.",{oy:ARA});
 if(yr)de("analizci","Sabahki notum: "+yr.slice(7));
 // --- karne
 const C=S.karne||{},tr=krn?"Korner":/ÇŞ/.test(i.p)?"Çifte şans":/Üst/.test(i.p)?"Üst":/Alt/.test(i.p)?"Alt":"Diğer",ar=O<1.1?"1,10 altı":O<1.2?"1,10–1,19":O<1.3?"1,20–1,29":"1,30 ve üstü",kt=basket?(C.secim||{}).Basket:(C.tur||{})[tr],kr=!basket&&(C.oran||{})[ar];
 if(kt&&kt.n>=5)de("skor",`Karneye baktım: ${basket?"basket":tr==="Diğer"?"bu tür":tr.toLocaleLowerCase("tr")} seçimlerimiz ${kt.tutan}/${kt.n} tuttu, ${say(kt.beklenen)} bekliyorduk.${kr&&kr.n>=5?` Oranı ${ar} olanlarda ${kr.tutan}/${kr.n}; hepsine 1 birim oynansa ${kr.n} birim ${bir(kr.donus)} birime dönerdi.`:""}`,{oy:kt.tutan>=kt.beklenen?DES:ARA});
 if(bitti)de("skor",bitti.res==="won"?"Karneye tuttu diye yazdım. Tek maç, hesabın doğru olduğunu göstermez.":`Karneye yattı diye yazdım. ${yz(i.pr)} güven, 100 denemenin ${100-Math.round(i.pr)} tanesinde yatmak demek.`,{son:true});
 // Ajanların kendi yazdığı tartışma varsa oylar oradan gelir; kurallı konuşmadan yalnızca güncel oran ve son hesap kalır
 if(Y){for(const k of Object.keys(N))if(k!=="veri")delete N[k];for(const s of Y.s)if(OY[s.oy])N[s.k]=OY[s.oy]}
 son=true;
 // Sabahki kuralın aynısı: piyasa (varsa modelle ortalaması), düşük görüş aşağı çeker
 let pr=i.pr;if(yeni!=null){const v=i.pl!=null;pr=v?(yeni+sy(i.pl))/2:basket?yeni:yeni-1;const q=mdl.slice(v?1:0);if(q.length){const m=q.reduce((x,z)=>x+z[1],0)/q.length;if(m<pr)pr=(pr+m)/2}pr=Math.floor(pr)}
 const ac=pr-basa;
 if(!bitti)de("risk",`Son hesap: güven ${yz(pr)}, gereken ${yz(basa)}. ${ac>=0?`${bir(ac)} puan artıdayız, yine de küçük kal.`:`${bir(-ac)} puan eksik. Tutma ihtimali yüksek olabilir ama fiyat düşük; bu güvenle oranın en az ${od(Math.ceil(1e4/pr)/100)} olması gerekirdi. Oyum pas.`}`,{oy:ac>=0?DES:KAR});
 const ad=o=>Object.keys(N).filter(k=>k!=="sef"&&N[k]===o).map(k=>M[k].ad),ve=L=>L.length>1?L.slice(0,-1).join(", ")+" ve "+L[L.length-1]:L[0]||"",iyi=ad(DES),orta=ad(ARA),kotu=ad(KAR),haber=Y&&(Y.src||[]).length;
 if(bitti)de("sef",`Sonuç belli: seçim ${bitti.res==="won"?"tuttu":bitti.res==="lost"?"yattı":"iptal oldu"}. Bu dosyayı kapatıyorum.`);
 else{const hd=od(Math.ceil(1e4/pr)/100),c=[];
  if(ac<0){c.push(iyi.length?`${ve(iyi)} seçimi beğeniyor ama ben yine de pas geçerdim.`:"Ben bu maçı pas geçerdim.");
   c.push(N.analizci===KAR?"Analizci maçın kendisine güvenmiyor, oran da bu riski karşılamıyor.":`Maç yatar demiyoruz, sorun oran: ${od(ko)} bu risk için az.`);
   if(orta.length)c.push(`${ve(orta)} da ikna olmuş değil.`);c.push(`Oran ${hd} ya da üstüne çıkarsa yeniden konuşuruz.`)}
  else{c.push(kotu.length?`${ve(kotu)} itiraz etti, haklı yanları var. Yine de oran bu riski karşılıyor.`:"Ciddi bir itiraz duymadım, oran da bu riski karşılıyor.");if(orta.length)c.push(`${ve(orta)} tam ikna olmadı.`);c.push(`Küçük oranda oynanabilir; oran ${hd} altına düşerse vazgeçerim.`)}
  if(pr<i.pr)c.push(`Sabah ${yz(i.pr)} diyorduk, güncel oranla ${yz(pr)} oldu.${pr<60?" Kupona bugün seçsek 60 sınırını geçemezdi.":""}`);
  if(bosluk&&!haber)c.push("Kadro haberini bulamadık, maçtan önce ilk 11'e bak.");
  de("sef",c.join(" "))}
 return Y?[...Y.s.map(s=>({...s,oy:OY[s.oy]})),{ara:bitti?"Maç bitti":"Şu anki oranla son kontrol"},...L.filter(x=>x.son)]:L}
/** Ajanların bu maç için yazdığı tartışma: {z: yazıldığı an, s: [{k,kime,t,oy}], src: [bağlantı]} */
const OY={get "+"(){return DES},get "0"(){return ARA},get "-"(){return KAR}};
function yazilan(kd){const a=S.ajan,y=yayinda(),T=a&&y&&a.gun===y.date&&((a.yorum||{}).tartisma||{})[kd];if(!T||!Array.isArray(T.s))return null;const s=T.s.filter(x=>x&&M[x.k]&&x.t).map(x=>({...x,kime:M[x.kime]?x.kime:undefined}));return s.length?{...T,s}:null}

/** Güncel oran: önce doğrudan iddaa.com, olmazsa sistemin yarım saatte bir çektiği dosya */
async function oranBul(i,F){let g;try{g=await Promise.race([guncel(i),new Promise((_,x)=>setTimeout(()=>x("süre"),6000))])}catch(x){g=undefined}
 if(g)return g;const o=F&&F.oran&&F.oran[i.p];if(!o)return g;
 return{o:o[0],pm:o[1],t:F.zaman,kay:g===undefined?"dosya":"kapali",basladi:F.bas&&Date.now()>=Date.parse(F.bas)}}

// ---- Oda içerikleri: yayındaki HER kupon maçı listelenir; ajan kaydı eksikse açıkça söylenir ----
const yayinda=()=>{const y=S.yayin,a=S.ajan;return y&&(!a||a.prova||y.date>=a.gun)?y:null},
 yayinMac=()=>{const y=yayinda();return y?y.coupons.flatMap(c=>c.items):[]},
 ajanMac=()=>{const y=yayinda(),a=S.ajan;return a&&(!y||a.gun===y.date)?(a.yorum||{}).mac||{}:{}};
// Analizcinin yazdıkları: önce o günkü kayıt, yoksa kupona işlenen notlar
function yazdigi(i){const x=ajanMac()[i.k||i.code];return(x&&x.why&&x.why.length?x.why:(i.why||[]).filter(w=>/^(Yorum|Kadro: |Eksik veri)/.test(w)))}
function analizOzet(){const I=yayinMac(),K=new Set(I.map(i=>String(i.code))),A=Object.entries(ajanMac()).filter(([c])=>!K.has(c));
 return{n:I.length,yazili:I.filter(i=>yazdigi(i).length).length,aday:A,deg:Object.values(ajanMac()).filter(x=>x.alt||x.yedek).length}}
function olcuTablo(i){const F=kornerli(i,((S.dosya||{}).mac||{})[i.code]||formdan(i)),t=tutKural(i.p.replace("Korner ","")),R=[],ek=(a,b)=>R.push(`<tr><td>${e(a)}</td><td>${e(b)}</td></tr>`),O=sy(i.o),mg=((i.why||[]).find(w=>/^Geçmiş maç istatistiği/.test(w))||"").match(/%([\d,]+)\.?$/);
 ek("Güven",yz(i.pr));if(i.pm!=null)ek("Piyasa (site payı çıkınca)",yz(sy(i.pm)));if(i.pl!=null)ek("iddaa·lab modeli",yz(sy(i.pl)));if(mg)ek("Gol hesabı",yz(sy(mg[1])));
 if(F&&t){const s=(M,f)=>{const L=M.map(f).filter(x=>x!=null);return L.length?`${L.filter(Boolean).length}/${L.length}`:""},h=m=>t(m[3],m[4],m[5],m[6]),a=m=>t(m[4],m[3],m[6],m[5]),g=F.gec;
  for(const[ad,v]of[[`${F.h}, son ${g.h.length} maç`,s(g.h,h)],[`${F.h}, kendi evinde`,s(g.h.filter(m=>m[1]),h)],[`${F.a}, son ${g.a.length} maç`,s(g.a,a)],[`${F.a}, deplasmanda`,s(g.a.filter(m=>!m[1]),a)],["Aralarındaki maçlar",s(g.ara,h)]])if(v)ek(ad,v+" tutardı")}
 if(F&&F.tablo)ek("Puan durumu",`${F.h} ${F.tablo.h.r}., ${F.a} ${F.tablo.a.r}. (${F.tablo.n} takım)`);
 ek(`${i.o} oran için gereken`,`${yz(100/O)}, ${bir(Math.abs(i.pr-100/O))} puan ${i.pr>=100/O?"artıda":"eksik"}`);return`<table class="tb">${R.join("")}</table>`}
const kupAd=c=>`<h3>${e(c.name)}</h3>`,macBas=i=>`<b>${e(i.m)}</b>`;
function analizIcerik(){const y=yayinda(),o=analizOzet();
 return(y?`<p class="soft">${tarih(y.date)} kuponları: ${o.n} maç</p>`+y.coupons.map(c=>kupAd(c)+c.items.map(i=>{const Y=yazdigi(i);return`<div class="k">${macBas(i)}<p>${e(i.p)} · ${e(i.o)}</p>${Y.length?Y.map(w=>`<p>${e(w)}</p>`).join(""):`<p class="uyari">Analizci bu maça yorum yazmamış. Aşağıdaki sayılar otomatik hesaptır.</p>`}${olcuTablo(i)}</div>`}).join("")).join(""):"")
 +(o.aday.length?`<h3>${y?"Kupona girmeyen adaylar":"Tartılan maçlar"}</h3>`+o.aday.map(([c,x])=>{const m=kod(c);return`<div class="k"><b>${e(m.m||"Maç "+c)}</b><p>${e(m.p||"")}${x.alt?` yerine ${e(x.alt)}`:""}${x.yedek?`, yerine ${e(kod(x.yedek).m||x.yedek)}`:""}</p>${x.neden?`<p>${e(x.neden)}</p>`:""}${(x.why||[]).map(w=>`<p class="soft">${e(w)}</p>`).join("")}</div>`}).join(""):"")}
// Araştırmacı ve risk odalarında kaydı eksik kalan yayındaki maçlar / kuponlar
function arastirmaEksik(){const v=new Set(bloklar().map(b=>b.kod));return yayinMac().filter(i=>!v.has(String(i.code))).map(i=>{const k=(i.why||[]).filter(w=>/^Kadro/.test(w)).pop();return`<div class="k">${macBas(i)}<p class="soft">${e(k||"Kadro: araştırma kaydı yok.")}</p></div>`}).join("")}
function riskKupon(){const y=yayinda();return y?y.coupons.map(c=>`<div class="k"><b>${e(c.name)}</b> · ${e(c.odd)}${riskli(c)}${c.note?`<p class="soft">${e(c.note)}</p>`:""}</div>`).join(""):""}

// Danışman: tartışma bitince aynı pencerede, API üzerinden (worker/) son görüş. Sayfada anahtar yoktur; aracıya yalnızca maç kodu gider.
const NEDEN={anahtar:"API anahtarı eksik ya da geçersiz.",bakiye:"API hesabında bakiye kalmamış.",yogun:"API şu an yoğun, birkaç dakika sonra yeniden dene.",gunluk:"Bugünkü soru hakkı doldu, yarın yenilenir.",basladi:"Maç başladı, danışman yalnızca maçtan önce konuşur.",mac:"Bu maç yayındaki kuponda görünmüyor.",deneme:"Bu maç için deneme hakkı bitti.",sure:"Cevap yarıda kaldı.",ag:"Danışmana ulaşamadım. İnternetini kontrol edip yeniden dene."},
 KARAR={oyna:"Oynanabilir",kucuk:"İlle oynayacaksan küçük",pas:"Pas geç",bekle:"İlk 11'i bekle"};
async function danisman(i,gec,canli){const s=document.getElementById("sonk");if(!s||!/^g?\d+$/.test(String(i.k||i.code)))return;
 const u=((await j("ayar.json"))||{}).danisman;if(!canli())return;
 if(!/^https?:\/\//.test(u||"")){if(!gec)s.innerHTML='<p class="soft">Danışman henüz bağlanmadı. Bağlanınca son sözü burada söyleyecek.</p>';return}
 const cagir=m=>fetch(`${u.replace(/\/$/,"")}/mac/${i.k||i.code}`,{method:m,cache:"no-store"}).then(r=>r.json()).catch(()=>({durum:"hata",neden:"ag"})),
  bal=h=>{s.innerHTML=`<div class="dns"><span class="yz" aria-hidden="true">D</span><div class="bal" role="status"><b>Danışman</b>${h}</div></div>`},
  dugme=not=>{s.innerHTML=`${not?`<p class="no" role="status">${e(not)}</p>`:""}${gec?"":'<button class="ana" id="dsor">Danışmana sor</button><small>Son haberlere bakar, cevabı burada verir. Maç başına bir kez.</small>'}`;const b=document.getElementById("dsor");if(b)b.onclick=()=>izle(cagir("POST"))},
  goster=d=>{bal(`<p class="krr"><b>${e(KARAR[d.karar]||KARAR.pas)}</b> · güven ${yz(d.guven)} · oran ${od(d.oran)}</p>${d.cevap.map(x=>`<p>${e(x)}</p>`).join("")}${d.degistirir?`<p><b>Fikrimi ne değiştirir?</b> ${e(d.degistirir)}</p>`:""}<p class="soft">${zaman(d.z)}${d.kaynak.length?" · Kaynaklar: "+d.kaynak.filter(x=>/^https:\/\//.test(x)).map(x=>`<a href="${e(x)}" rel="noopener">${e(x.split("/")[2].replace(/^www\./,""))}</a>`).join(", "):" · Web'den doğrulanmış kaynak gelmedi"}</p>`)},
  izle=async ilk=>{bal('<p>Haberlere bakıyorum, bir iki dakika sürebilir. Pencereyi kapatsan da cevap kaybolmaz.</p><div class="yaz" aria-hidden="true"><i></i><i></i><i></i></div>');let c=await ilk,ag=0;
   for(let n=0;n<150&&canli();n++){if(c.durum==="tamam")return goster(c.sonuc);if(c.durum!=="calisiyor"&&!(c.neden==="ag"&&n&&++ag<5))return dugme(NEDEN[c.neden]||"Danışman cevap veremedi, yeniden deneyebilirsin.");await new Promise(r=>setTimeout(r,DBEK));c=await cagir("GET")}if(canli())dugme("Cevap gecikti. Biraz sonra bu pencereyi yeniden aç.")};
 const c=await cagir("GET");if(!canli())return;if(c.durum==="tamam")goster(c.sonuc);else if(c.durum==="calisiyor")izle(c);else dugme(c.neden==="ag"&&!gec?NEDEN.ag:"")}
let DBEK=3000;
