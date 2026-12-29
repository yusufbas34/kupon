/* Site girişi: şifreyi Cloudflare'deki aracı denetler (worker/, /giris). Şifre burada ve depoda yazmaz, cihazda yalnızca 180 günlük giriş anahtarı durur.
   Aracıda şifre kurulu değilse site açıktır. window.GIRIS merdiven eşlemesinde de kullanılır. */
(()=>{
 const AD="giris",yerel=/^(localhost|127\.)/.test(location.hostname)&&!/[?&]kilit/.test(location.search),h=document.documentElement;
 let a="";try{a=localStorage.getItem(AD)||""}catch(x){}
 const adres=fetch("ayar.json",{cache:"no-store"}).then(r=>r.json()).then(d=>String(d.danisman||"").replace(/\/$/,"")),
  cagir=async(yol,veri,yetki=a)=>fetch(await adres+yol,{method:veri?"POST":"GET",cache:"no-store",headers:yetki?{Authorization:"Bearer "+yetki}:{},body:veri?JSON.stringify(veri):undefined}),
  cik=()=>{try{localStorage.removeItem(AD)}catch(x){}location.reload()};
 window.GIRIS={get anahtar(){return a},async istek(yol,veri){const r=await cagir(yol,veri);if(r.status===401&&!yerel)cik();return r.ok?r.json():null},cik};
 if(yerel)return;
 if(a){cagir("/giris").then(async r=>{if(r.status===401)cik();else if(r.ok&&!(await r.json()).sifre){a="";localStorage.removeItem(AD)}}).catch(()=>{});return}
 h.classList.add("kilitli");
 const hazir=new Promise(z=>document.body?z():document.addEventListener("DOMContentLoaded",z));
 const kutu=async ic=>{await hazir;let k=document.getElementById("kilit");if(!k){k=document.createElement("div");k.id="kilit";document.body.append(k)}k.innerHTML=ic;return k};
 const bak=async()=>{let r;try{r=await cagir("/giris")}catch(x){}
  if(r&&(r.status===404||r.ok&&!(await r.json()).sifre)){h.classList.remove("kilitli");const k=document.getElementById("kilit");if(k)k.remove();return}
  if(!r||!r.ok){const k=await kutu('<div><h1>Bağlanılamadı</h1><p>İnternetini kontrol edip yeniden dene.</p><button type="button">Yeniden dene</button></div>');k.querySelector("button").onclick=bak;return}
  const k=await kutu('<form><h1>Günün kuponları</h1><label for="sfr">Şifre</label><input type="text" name="username" value="kupon" autocomplete="username" hidden><input id="sfr" type="password" autocomplete="current-password" required><p id="sfn" role="alert"></p><button>Giriş yap</button></form>'),f=k.querySelector("form"),s=k.querySelector("#sfr"),n=k.querySelector("#sfn"),b=k.querySelector("button");s.focus();
  f.onsubmit=async x=>{x.preventDefault();n.textContent="";b.disabled=true;b.textContent="Kontrol ediliyor…";let r;try{r=await cagir("/giris",{sifre:s.value},"")}catch(x){}
   if(r&&r.ok){const y=await r.json();if(y.anahtar)try{localStorage.setItem(AD,y.anahtar)}catch(x){}location.reload();return}
   b.disabled=false;b.textContent="Giriş yap";n.textContent=!r?"Bağlanılamadı, yeniden dene.":r.status===429?"Çok fazla deneme oldu. 15 dakika sonra yeniden dene.":r.status===401?"Şifre yanlış.":"Şu an giriş yapılamadı, yeniden dene.";s.select()}};
 bak()})();
