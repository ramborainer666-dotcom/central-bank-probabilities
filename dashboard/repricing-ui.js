/* User-interface for weekly seven-calendar-day repricing.
 * Source separation is enforced by dashboard/repricing.js. */
(function(){
"use strict";
let report=null,rankMonths=6,fxMonths=6,periodWeeks=1,noteText="",loadedData=null;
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
function drawWeeklyCurve(){
 if(!report)return;
 const b=bank,r=report.rates[b];
 document.querySelector("#repricingCurveBank").textContent=labels[b];
 if(!r){
   plot(document.querySelector("#weeklyCurve"),[],{empty:"Kein vergleichbarer Zinspfad für diese Zentralbank"});
   document.querySelector("#weeklyCurveLegend").innerHTML="";
   document.querySelector("#weeklyCurveNote").textContent=b==="BOC"?"BoC: Prognosemarkt, kein CORRA-Zinspfad. Prozentpunkt-Veränderung weiter unten.":"Für "+periodWeeks+" Woche(n) fehlen Vergleichssnapshot oder verlässliche Laufzeitpunkte.";
   return;
 }
 const ts=Date.now();
 const make=which=>Repricing.MONTHS.map(m=>({x:Repricing.addMonths(ts,m),y:r.curves[which][m]})).filter(p=>val(p.y));
 plot(document.querySelector("#weeklyCurve"),[
   {color:COLORS[b],points:make("current")},
   {color:COLORS[b],points:make("previous"),alpha:.35,lineWidth:2}],{suffix:"bp"});
 document.querySelector("#weeklyCurveLegend").innerHTML='<span style="--legend-color:'+COLORS[b]+'">Letzter Snapshot</span> <span style="--legend-color:'+COLORS[b]+';--legend-opacity:.35">Vor '+periodWeeks+' Woche(n)</span>';
 document.querySelector("#weeklyCurveNote").textContent='Aktueller Snapshot: '+germanDate(Date.parse(r.latestAt))+
 '; Vergleich: '+germanDate(Date.parse(r.previousAt))+' ('+r.elapsedDays.toFixed(1).replace(".",",")+
 ' Tage). Relativer Vorwärtshorizont ab dem jeweiligen Snapshot. Kurven außerhalb der Datenabdeckung nicht fortgesetzt.';
}
function renderFx(){
 const pairs=["EURUSD","GBPUSD","USDJPY","EURJPY","AUDNZD","AUDJPY","GBPCHF","EURCHF","NZDUSD","AUDUSD","CADJPY","AUDCAD"];
 const rows=pairs.map(pair=>{
  const n=Repricing.relative(pair,report.rates,fxMonths);
  return '<tr><td>'+pair+'</td><td class="num">'+
   (val(n)?'<strong style="color:'+(n>=0?"#62d4a0":"#ee8e91")+'">'+signed(n)+' bp</strong>':'<span class="muted">–</span>')+
   '</td></tr>';
 }).join("");
 document.querySelector("#repricingFX").innerHTML='<table><tr><th>FX-Paar</th><th style="text-align:right">Δ relativer '+fxMonths+'M-Zinspfad</th></tr>'+
 rows+'</table><p class="repricing-caption">Unterschiedliche Quellenmethoden (besonders RBA) begrenzen die Vergleichbarkeit. Keine FX-Kursprognose.</p>';
}
function renderMeetings(){
 const rows=Repricing.BANKS.map(b=>{
  const x=report.meetings[b];
  if(!x?.delta)return '<tr><td><strong>'+b+'</strong></td><td colspan="4" class="muted">'+html(x?.reason||"Nicht verfügbar")+'</td></tr>';
  const type=x.source==="prediction_market"?"Prognosemarkt":x.source==="futures_model"?"isoliertes Futures-Modell":"kumulierte Wahrscheinlichkeit";
  return '<tr><td><strong>'+b+'</strong><div class="repricing-caption">'+type+'</div></td>'+
    '<td>'+html(x.meetingDate)+'</td><td class="num">'+signed(x.delta.hike)+' pp</td><td class="num">'+signed(x.delta.hold)+
    ' pp</td><td class="num">'+signed(x.delta.cut)+' pp</td></tr>';
 }).join("");
 document.querySelector("#repricingMeetings").innerHTML='<div style="overflow-x:auto"><table><tr><th>Bank / Messgröße</th><th>Meeting</th><th>Δ Hike</th><th>Δ Hold</th><th>Δ Cut</th></tr>'+rows+'</table></div>';
}
function renderNote(){
 const rank=report.rankings[rankMonths];
 const lines=["ZENTRALBANKEN – LETZTE "+(7*periodWeeks)+" KALENDERTAGE","Rückblick: "+periodWeeks+" Woche(n); Vergleich der letzten verfügbaren Snapshots",
   "Veränderung der "+rankMonths+"M-Zinserwartung in Basispunkten:"];
 for(const b of Repricing.BANKS){
  const n=report.rates[b]?.changes[rankMonths];
  lines.push("• "+labels[b]+": "+(val(n)?signed(n)+" bp":"keine vergleichbaren bp-Daten"));
 }
 lines.push("","Stärkstes hawkishes Repricing: "+(rank.top?rank.top.currency+" ("+signed(rank.top.changes[rankMonths])+" bp)":"nicht bestimmbar"));
 lines.push("Stärkstes dovishes Repricing: "+(rank.bottom?rank.bottom.currency+" ("+signed(rank.bottom.changes[rankMonths])+" bp)":"nicht bestimmbar"));
 lines.push("","Meeting-Wahrscheinlichkeiten (pp; unterschiedliche Modelle nicht direkt vergleichbar):");
 for(const b of Repricing.BANKS){
  const x=report.meetings[b];
  if(x?.delta)lines.push("• "+b+" "+x.meetingDate+": Hike "+signed(x.delta.hike)+
   " pp, Hold "+signed(x.delta.hold)+" pp, Cut "+signed(x.delta.cut)+" pp"+
   (x.source==="cumulative_model"?" (kumuliert)":""));
 }
 lines.push("","Hinweis: Zinserwartungen sind keine FX-Kursprognose; keine Schätzung fehlender Laufzeiten.");
 noteText=lines.join("\n");
 document.querySelector("#weeklyNote").textContent=noteText;
}
function render(){
 if(!report)return;
 renderSummary();drawWeeklyCurve();renderMeetings();renderFx();renderNote();
}
async function load(){
 if(!window.Repricing){document.querySelector("#repricingCoverage").textContent="Repricing-Modul konnte nicht geladen werden.";return;}
 const files=["../data/latest.json","../data/history.json","../data/boc_prediction_market_latest.json",
   "../data/boc_prediction_market_history.json","../data/rba_external_model_latest.json","../data/rba_external_model_history.json"];
 try{
  const parts=await Promise.all(files.map(path=>fetch(path,{cache:"no-store"}).then(response=>{
    if(!response.ok)throw Error(path+": "+response.status);return response.json();
  })));
  const [mainLatest,mainHistory,bocLatest,bocHistory,rbaLatest,rbaHistory]=parts;
  loadedData={mainLatest,mainHistory,bocLatest,bocHistory,rbaLatest,rbaHistory};
  report=Repricing.build(loadedData,Date.now(),periodWeeks);
  render();
 }catch(e){document.querySelector("#repricingCoverage").textContent="Wochenvergleich nicht verfügbar: "+e.message;}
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
  document.querySelector("#weeklyCurvePeriod").textContent="vor "+periodWeeks+" Woche(n)";
  document.querySelector("#meetingChangePeriod").textContent="Rückblick "+periodWeeks+" Woche(n)";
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
document.querySelector("#copyWeeklyNote").addEventListener("click",async()=>{
 if(!noteText)return;
 try{await navigator.clipboard.writeText(noteText);document.querySelector("#copyWeeklyNote").textContent="Kopiert";}
 catch(e){document.querySelector("#copyWeeklyNote").textContent="Kopieren nicht möglich";}
});
window.renderWeeklyRepricingCurve=drawWeeklyCurve;
load();
})();
