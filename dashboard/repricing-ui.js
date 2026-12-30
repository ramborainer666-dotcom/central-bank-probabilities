/* User-interface for weekly seven-calendar-day repricing.
 * Source separation is enforced by dashboard/repricing.js. */
(function(){
"use strict";
let report=null,rankMonths=6,fxMonths=6,periodWeeks=1,loadedData=null;
const val=x=>typeof x==="number"&&Number.isFinite(x);
const signed=x=>val(x)?(x>=0?"+":"")+x.toFixed(1).replace(".",","):"–";
const germanDate=t=>Number.isFinite(t)?new Date(t).toLocaleDateString("de-DE",{day:"2-digit",month:"2-digit",year:"numeric"}):"–";
const labels={FED:"USD / FED",ECB:"EUR / ECB",BOE:"GBP / BOE",BOC:"CAD / BoC",RBA:"AUD / RBA",RBNZ:"NZD / RBNZ",BOJ:"JPY / BoJ",SNB:"CHF / SNB"};
const html=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function cellBg(n){return n>=0?"rgba(28,150,108,"+Math.min(.66,.12+Math.abs(n)/65)+")":"rgba(210,81,91,"+Math.min(.66,.12+Math.abs(n)/65)+")";}
function renderSummary(){
 const rank=report.rankings[rankMonths],top=rank.top,bottom=rank.bottom;
 const stat=(caption,item)=>'<div class="repricing-stat"><div class="repricing-caption">'+caption+'</div><strong>'+
 (item?html(item.currency)+' '+signed(item.changes[rankMonths])+' bp':'Keine Daten')+
 '</strong><div class="repricing-caption">'+(item?(item.source==="futures_model"?"RBA · eigenständiges Futures-Modell":"Central Bank Watch · Zinspfad"):"Nicht genügend historische Werte")+'</div></div>';
 document.querySelector("#repricingSummary").innerHTML=stat("Stärkstes hawkishes Repricing",top)+stat("Stärkstes dovishes Repricing",bottom);
 const rows=Repricing.BANKS.map(b=>{
   const rate=report.rates[b];
   const cols=Repricing.MONTHS.map(m=>{
     const x=rate?.changes[m];
     return '<td>'+(val(x)?'<span class="repricing-cell" style="background:'+cellBg(x)+'">'+signed(x)+'</span>'
     :'<span class="repricing-cell repricing-no-data" title="Keine gültigen Vergleichsdaten">–</span>')+'</td>';
   }).join("");
   return '<tr><td><strong style="color:'+COLORS[b]+'">'+b+'</strong><div class="repricing-caption">'+(b==="BOC"?"nur pp":"bp")+'</div></td>'+cols+'</tr>';
 }).join("");
 document.querySelector("#repricingHeatmap").innerHTML='<div style="overflow-x:auto"><table class="repricing-table"><thead><tr><th>Zentralbank</th>'+
 Repricing.MONTHS.map(m=>'<th>'+m+'M</th>').join("")+'</tr></thead><tbody>'+rows+'</tbody></table></div>';
 const snapshots=Repricing.BANKS.filter(b=>report.pairs[b]?.before).length;
 document.querySelector("#repricingCoverage").textContent='Rückblick: '+periodWeeks+' Woche(n) (ca. '+(7*periodWeeks)+' Tage). Vergleichsdaten bei '+snapshots+'/8 Banken. '+rank.coverage+
 '/8 mit gültigem '+rankMonths+'M-Vergleich. Grün = hawkisher, Rot = dovisher. BoC nur als pp-Veränderung. Keine Extrapolation fehlender Laufzeiten.';
}
function renderFx(){
 const pairs=["EURUSD","GBPUSD","USDJPY","EURJPY","AUDNZD","AUDJPY","GBPCHF","EURCHF","NZDUSD","AUDUSD","CADJPY","AUDCAD"];
 const sorted=Repricing.sortedFxChanges(pairs,report.rates,fxMonths);
 const rows=sorted.map(({pair,change:n})=>{
  return '<tr><td>'+pair+'</td><td class="num">'+
   (val(n)?'<strong style="color:'+(n>=0?"#62d4a0":"#ee8e91")+'">'+signed(n)+' bp</strong>':'<span class="muted">–</span>')+
   '</td></tr>';
 }).join("");
 document.querySelector("#repricingFX").innerHTML='<table><tr><th>FX-Paar</th><th style="text-align:right">Δ relativer '+fxMonths+'M-Zinspfad</th></tr>'+
 rows+'</table><p class="repricing-caption">Sortiert nach größter absoluter Veränderung (|bp|) absteigend. Fehlende Werte unten. Unterschiedliche Quellenmethoden (besonders RBA) begrenzen die Vergleichbarkeit. Keine FX-Kursprognose.</p>';
}
function render(){
 if(!report)return;
 renderSummary();renderFx();
 window.bankMeetingRepricing=report;
 if(typeof renderCards==="function")renderCards();
}
async function fetchJson(path){
 let lastError=null;
 for(let attempt=0;attempt<2;attempt++){
   try{
     const response=await fetch(path,{cache:"no-store"});
     if(!response.ok)throw Error("HTTP "+response.status);
     return await response.json();
   }catch(e){lastError=e;if(attempt===0)await new Promise(r=>setTimeout(r,350));}
 }
 throw Error(path+" – "+(lastError?.message||"Unbekannter Abruffehler"));
}
async function load(){
 if(!window.Repricing){document.querySelector("#repricingCoverage").textContent="Repricing-Modul konnte nicht geladen werden.";return;}
 const files=[
  ["mainLatest","../data/latest.json"],
  ["mainHistory","../data/history.json"],
  ["bocLatest","../data/boc_prediction_market_latest.json"],
  ["bocHistory","../data/boc_prediction_market_history.json"],
  ["rbaLatest","../data/rba_external_model_latest.json"],
  ["rbaHistory","../data/rba_external_model_history.json"]
 ];
 const results=await Promise.allSettled(files.map(([key,path])=>fetchJson(path)));
 const data={};
 const errors=[];
 for(let i=0;i<results.length;i++){
   const [key,path]=files[i],result=results[i];
   if(result.status==="fulfilled")data[key]=result.value;
   else{
     errors.push(result.reason?.message||path+" – Abruf fehlgeschlagen");
     data[key]=key.endsWith("History")?[]:{records:[]};
   }
 }
 loadedData=data;
 try{
   report=Repricing.build(loadedData,Date.now(),periodWeeks);
   render();
   const target=document.querySelector("#repricingCoverage");
   if(errors.length){
     const critical=results[0].status!=="fulfilled"||results[1].status!=="fulfilled";
     const note=(critical?"Hauptdaten eingeschränkt. ":"Einzelne Zusatzquellen nicht verfügbar. ")+
        "Fehlgeschlagene Dateien: "+errors.join("; ")+". Andere Quellen bleiben sichtbar.";
     target.textContent+=" "+note;
     target.style.color="#f0c875";
   }else target.style.color="";
 }catch(e){
   document.querySelector("#repricingCoverage").textContent="Wochenvergleich nicht verfügbar: "+e.message+
      (errors.length?" · Ladefehler: "+errors.join("; "):"");
 }
}

for(const btn of document.querySelectorAll("[data-period-weeks]")){
 btn.addEventListener("click",()=>{
  const selected=Number(btn.dataset.periodWeeks);
  if(!Repricing.WEEKS.includes(selected)||!loadedData)return;
  periodWeeks=selected;
  document.querySelectorAll("[data-period-weeks]").forEach(b=>{
    const active=Number(b.dataset.periodWeeks)===selected;
    b.classList.toggle("selected",active);
    b.setAttribute("aria-pressed",String(active));
  });
  document.querySelector("#repricePeriodTitle").textContent="letzte "+periodWeeks+" Woche(n)";
  report=Repricing.build(loadedData,Date.now(),periodWeeks);
  render();
 });
}
for(const btn of document.querySelectorAll("[data-reprice-horizon]")){
 btn.addEventListener("click",()=>{
  rankMonths=Number(btn.dataset.repriceHorizon);
  document.querySelectorAll("[data-reprice-horizon]").forEach(b=>b.classList.toggle("selected",Number(b.dataset.repriceHorizon)===rankMonths));
  render();
 });
}
for(const btn of document.querySelectorAll("[data-fx-horizon]")){
 btn.addEventListener("click",()=>{
  fxMonths=Number(btn.dataset.fxHorizon);
  document.querySelectorAll("[data-fx-horizon]").forEach(b=>b.classList.toggle("selected",Number(b.dataset.fxHorizon)===fxMonths));
  renderFx();
 });
}
load();
})();
