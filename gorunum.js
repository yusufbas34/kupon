// Kupon kartı ve analiz görünümü. Veri biçimi: engine/kupon.py. index.html yükler, Kupon Takibi sayfasına aynısı gömülür.
const Gorunum=(()=>{
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num=s=>parseFloat(String(s??"").replace(",","."))||0;
const tr=(x,n=1)=>x.toFixed(n).replace(".",",");
const buyuk=s=>s.charAt(0).toLocaleUpperCase("tr")+s.slice(1);
const bask=c=>c.sport==="basketbol";
const sirala=L=>[...(L||[])].sort((a,b)=>bask(a)-bask(b)||num(b.conf)-num(a.conf));

// "ÇŞ 1-2" -> "Maç berabere bitmez". Tanınmayan seçim olduğu gibi yazılır.
function secim(i){
 const p=String(i.p||""),[h,a]=String(i.m||"").split(" – ");let x;
 if((x=/^(.*?)\s*\(([^()]*(?:maz|mez|maç|yarı|kazanır|atar|kaybeder)[^()]*)\)$/.exec(p)))return buyuk(x[2]);
 const k=p.replace(/\s*\([^()]*\)$/,"");
 if(k==="ÇŞ 1-2")return"Maç berabere bitmez";
 if(k==="ÇŞ 1-X")return`${h} kaybetmez`;
 if(k==="ÇŞ X-2")return`${a} kaybetmez`;
 if((x=/^MS ([1X2])$/.exec(k)))return x[1]==="X"?"Maç berabere biter":`${x[1]==="1"?h:a} kazanır`;
 if(k==="KG Var")return"İki takım da gol atar";
 if(k==="KG Yok")return"En az bir takım gol atamaz";
 if((x=/^(?:(İY|Ev|Dep) )?(\d),5 (Alt|Üst)$/.exec(k))){
  const n=+x[2],t=x[1]==="Ev"?h:x[1]==="Dep"?a:"",yer=t||(x[1]==="İY"?"İlk yarıda":"Maçta");
  if(x[3]==="Üst")return`${yer} en az ${n+1} gol ${t?"atar":"olur"}`;
  return n?`${yer} en fazla ${n} gol ${t?"atar":"olur"}`:`${yer} gol ${t?"atamaz":"olmaz"}`}
 if((x=/^Hnd \([^)]*\) [12]: (.+) \+(\d+),5$/.exec(p)))return`${x[1]} kazanır ya da en fazla ${x[2]} farkla kaybeder`;
 return p}

const DURUM={won:"Tuttu",lost:"Yattı",void:"İptal",pending:"Bekliyor",skipped:"Oynanmadı"};
// macAttr(i): maç düğmesinin veri özniteliği; alt: kartın altındaki düğmeler (hazır HTML).
function kart(c,durum,macAttr,alt){
 const it=c.items||[],bitti=durum!=="pending";
 return `<article class="kp ${esc(durum)}"><header><h3>${esc(c.name)}<small>${bitti?`<span class="durum ${esc(durum)}">${DURUM[durum]||""}</span> · `:""}${it.length>1?`${it.length} maç birlikte tutma ihtimali`:"Tutma ihtimali"} %${Math.round(num(c.conf))}</small></h3><div class="odd" title="Toplam oran">${esc(c.odd)}</div></header>
 ${it.map(i=>`<button type="button" class="mc" ${macAttr(i)}><time>${esc(i.t)}</time><div><b>${esc(i.m)}</b><span>${esc(secim(i))}</span>${i.score?`<span class="${esc(i.res)}">${DURUM[i.res]||""} · ${esc(i.score)}</span>`:i.res&&i.res!=="pending"?`<span class="${esc(i.res)}">${DURUM[i.res]||""}</span>`:""}</div><i>${esc(i.o)}<u>Analiz</u></i></button>`).join("")}
 <footer>${c.note?`<p>${esc(c.note)}</p>`:""}${alt||""}</footer></article>`}

const cizgi=(ad,v,on)=>`<div class="cz${on?" on":""}"><span>${esc(ad)}</span><i><s style="width:${Math.max(0,Math.min(100,num(v)))}%"></s></i><b>%${Math.round(num(v))}</b></div>`;
const kis=(w,re)=>buyuk(w.replace(re,""));

function takim(f){
 const L=(f&&f.last)||[];if(!L.length)return"";
 const g=x=>x.ft.split("-").map(Number),o=k=>tr(L.reduce((t,x)=>t+g(x)[k],0)/L.length);
 return `<div class="tk"><p><b>${esc(f.team)}</b><span>maç başı ${o(0)} attı, ${o(1)} yedi</span></p><div class="s5">${L.slice(0,5).map(x=>`<span class="${esc(x.r)}">${esc(x.ft)}<small>${esc(x.r)}</small></span>`).join("")}</div></div>`}
const liste=f=>!f||!(f.last||[]).length?"":`<h4>${esc(f.team)}, maç maç</h4><div class="ml">${f.last.map(x=>`<small>${esc(x.d.slice(8,10)+"."+x.d.slice(5,7))}</small><span>${esc(x.opp)}</span><b>${esc(x.ft)}</b><small>İY ${esc(x.ht)}</small>`).join("")}</div>`;

function analiz(i,bilgi){
 const W=(i.why||[]).map(String),bul=re=>W.filter(w=>re.test(w));
 const yorum=bul(/^(Yorum|Sabah kontrolü)/),risk=bul(/^Risk/),kadro=bul(/^Kadro/).pop();
 const gm=W.map(w=>/^Geçmiş maç istatistiği:.*%([\d,]+)\.$/.exec(w)).find(Boolean);
 const guven=[["Nesine oranı",i.pm],["iddaa·lab modeli",i.pl],["football-charts",i.pf],["Dış piyasa",i.px],["Geçmiş maçlar",gm&&gm[1]]].filter(x=>x[1]!=null&&x[1]!=="");
 const top=W.map(w=>/^(Gol|Korner|Sarı kart) birleşik: beklenen toplam ([\d,]+).*?→ (.+)\.$/.exec(w)).filter(Boolean).map(x=>({ad:x[1],n:x[2],u:[...x[3].matchAll(/([\d,]+) üst %(\d+)/g)].map(y=>[y[1],y[2]])}));
 const ara=W.map(w=>/^Aralarındaki son (\d+) maç istatistiği: (.+);/.exec(w)).find(Boolean),f=i.form||{};
 const sec=/^(?:İY )?(\d,5) (?:Alt|Üst)/.exec(i.p||""),tekGol=sec&&!/^İY/.test(i.p);
 const dikkat=[...risk.map(w=>kis(w,/^Risk:\s*/)),...(W.some(w=>/^Model:.*kapsamıyor/.test(w))?["Model bu maçı kapsamıyor; güven yalnızca oran ve geçmiş maçlara dayanıyor."]:[]),...(kadro?[kis(kadro,/^Kadro( ve sakatlık)?:\s*/).replace(/^Kontrol edilmedi\.?$|^Otomatik sistem kontrol etmedi\.?$/,"Kadro ve sakatlık kontrol edilmedi.")]:[])];
 return `<div class="an"><h2>${esc(i.m)}</h2><p class="alt0">${esc([i.l,i.t,bilgi].filter(Boolean).join(" · "))}</p>
 <div class="sec"><div><b>${esc(secim(i))}</b><span>${secim(i)===i.p?"Oran":esc(i.p)+" · oran"} ${esc(i.o)}</span></div><strong>%${esc(i.pr)}<small>tutma ihtimali</small></strong></div>
 ${i.score?`<p class="kisa"><b class="durum ${esc(i.res)}">${DURUM[i.res]||""}</b> · ${esc(i.score)}</p>`:""}
 ${yorum.length?`<p class="kisa">${yorum.map(w=>esc(kis(w,/^Yorum:\s*/))).join(" ")}</p>`:""}
 ${guven.length>1?`<section><h4>Güven nereden geliyor?</h4>${guven.map(x=>cizgi(x[0],x[1])).join("")}</section>`:""}
 ${top.map(t=>`<section><h4>Maçta beklenen ${t.ad.toLocaleLowerCase("tr")}: ${esc(t.n)}</h4>${t.u.map(([c,p])=>cizgi(`En az ${Math.ceil(num(c))}`,p,t.ad==="Gol"&&tekGol&&sec[1]===c)).join("")}</section>`).join("")}
 ${takim(f.h)||takim(f.a)?`<section><h4>Son 5 maç</h4>${takim(f.h)}${takim(f.a)}<p class="ack">En yeni maç solda, takımın kendi golü önde. G galibiyet, B beraberlik, M mağlubiyet.</p></section>`:""}
 ${ara?`<section><h4>Aralarındaki son ${esc(ara[1])} maç</h4><ul>${ara[2].split(" · ").map(x=>`<li>${esc(x)}</li>`).join("")}</ul></section>`:""}
 ${dikkat.length?`<section><h4>Dikkat</h4><ul>${dikkat.map(x=>`<li>${esc(x)}</li>`).join("")}</ul></section>`:""}
 <details${yorum.length||top.length?"":" open"}><summary>Bütün notlar ve kaynaklar</summary>${liste(f.h)}${liste(f.a)}
 ${(i.alt||[]).length?`<h4>Diğer seçenekler</h4><ul>${i.alt.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`:""}
 <h4>Hesap notları</h4><ul>${W.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>
 ${(i.src||[]).length?`<h4>Kaynaklar</h4><ul>${i.src.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`:""}</details></div>`}
return{esc,num,secim,sirala,kart,analiz}})();
