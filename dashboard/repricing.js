/* Seven-calendar-day repricing calculations. No network access, no fabricated points.
 * Source-specific snapshots are NEVER blended into a common probability measure.
 * Export a pure module for browser and Node regression tests. */
(function(root,factory){
  const api=factory();
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  if(root)root.Repricing=api;
})(typeof window!=="undefined"?window:undefined,function(){
"use strict";
const DAY=86400000;
const MONTHS=[3,6,9,12];
const WEEKS=[1,2,3,4,6,8];
const BANKS=["FED","ECB","BOE","BOC","RBA","RBNZ","BOJ","SNB"];
const CURRENCIES={FED:"USD",ECB:"EUR",BOE:"GBP",BOC:"CAD",RBA:"AUD",RBNZ:"NZD",BOJ:"JPY",SNB:"CHF"};
const sourceType=b=>b==="BOC"?"prediction_market":b==="RBA"?"futures_model":"cumulative_model";
const observed=(r,b)=>Date.parse(b==="RBA"?(r.source_asof_utc||r.retrieved_at):r.retrieved_at);
const valid=(r)=>r&&r.meeting_date&&Number.isFinite(Date.parse(r.meeting_date+"T00:00:00Z"));
function addMonths(timestamp,m){
 const d=new Date(timestamp);
 const yr=d.getUTCFullYear(),mo=d.getUTCMonth()+m;
 const start=new Date(Date.UTC(yr,mo,1));
 const days=new Date(Date.UTC(start.getUTCFullYear(),start.getUTCMonth()+1,0)).getUTCDate();
 start.setUTCDate(Math.min(d.getUTCDate(),days));
 return start.getTime();
}
function snapshotRows(all,b){
 const map=new Map();
 for(const r of all||[]){
   if(r.bank!==b||!valid(r))continue;
   const t=observed(r,b);
   if(!Number.isFinite(t))continue;
   const key=String(t);
   if(!map.has(key))map.set(key,{t,rows:[]});
   map.get(key).rows.push(r);
 }
 return [...map.values()].sort((a,c)=>a.t-c.t)
   .map(s=>({...s,rows:s.rows.sort((a,c)=>a.meeting_date.localeCompare(c.meeting_date))}));
}
function newestAnchor(b,main,extra){
 const dataset=b==="BOC"?extra.boc:b==="RBA"?extra.rba:main;
 const times=dataset.map(s=>s.t);
 return times.length?Math.max(...times):NaN;
}
function makeSourceHistory(data){
 const mainHistory=data.mainHistory||[];
 const bocHistory=data.bocHistory||[];
 const rbaHistory=data.rbaHistory||[];
 const groups={};
 for(const b of BANKS){
   const entries=b==="BOC"?bocHistory:b==="RBA"?rbaHistory:mainHistory;
   groups[b]=snapshotRows(entries,b);
   const doc=b==="BOC"?data.bocLatest:b==="RBA"?data.rbaLatest:data.mainLatest;
   if(doc&&Array.isArray(doc.records)&&doc.records.some(r=>r.bank===b)){
     const records=doc.records.filter(r=>r.bank===b&&valid(r));
     const t=b==="RBA"?Date.parse(doc.source_asof_utc):Date.parse(doc.retrieved_at);
     if(Number.isFinite(t)&&records.length&&!groups[b].some(x=>x.t===t)){
       groups[b].push({t,rows:records.sort((a,c)=>a.meeting_date.localeCompare(c.meeting_date))});
       groups[b].sort((a,c)=>a.t-c.t);
     }
   }
 }
 return groups;
}
function weekPair(snapshots,now=Date.now(),weeks=1){
 if(!WEEKS.includes(weeks))return {reason:"Ungültiger Rückblick"};
 if(!snapshots?.length)return {reason:"Keine Historie"};
 const current=[...snapshots].reverse().find(s=>s.t<=now+5*60000&&s.t>=now-5*DAY);
 if(!current)return {reason:"Kein aktueller Snapshot (älter als 5 Tage)"};
 const target=current.t-weeks*7*DAY;
 const candidates=snapshots.filter(s=>s.t<=target+12*3600000&&s.t>=target-3*DAY&&s.t<current.t);
 if(!candidates.length)return {current,reason:"Kein Vergleichssnapshot ungefähr "+(weeks*7)+" Tage zuvor"};
 const before=candidates.reduce((a,b)=>Math.abs(a.t-target)<=Math.abs(b.t-target)?a:b);
 return {current,before,elapsedDays:(current.t-before.t)/DAY,weeks};
}
function numeric(x){return typeof x==="number"&&Number.isFinite(x)}
function baseRate(rows,b){
 const first=rows?.[0];
 const step=b==="RBA"?first?.expected_move_bps:first?.incremental_expected_bps;
 if(!numeric(first?.implied_rate_pct)||!numeric(step))return null;
 return first.implied_rate_pct-step/100;
}
/* Evaluate each snapshot at the SAME absolute future calendar date.
 * Policy-rate paths are step functions: only scheduled meetings change the
 * expectation. Sum the original bp increments (not rounded implied rates).
 * Never extrapolate beyond the last priced meeting. */
function curveAtDate(snapshot,b,targetDate){
 if(b==="BOC"||!Number.isFinite(targetDate)||!Number.isFinite(snapshot?.t)||targetDate<snapshot.t)return null;
 const rows=snapshot.rows||[];
 if(!rows.length)return null;
 const dated=rows.map(r=>({date:Date.parse(r.meeting_date+"T00:00:00Z"),
   move:b==="RBA"?r.expected_move_bps:r.incremental_expected_bps}))
   .sort((a,c)=>a.date-c.date);
 if(dated.some(r=>!Number.isFinite(r.date)))return null;
 if(targetDate>dated[dated.length-1].date+DAY)return null;
 let sum=0;
 for(const r of dated){
   if(r.date>targetDate)break;
   if(!numeric(r.move))return null;
   sum+=r.move;
 }
 return sum;
}
function curveAt(snapshot,b,horizonMonths){
 if(!snapshot)return null;
 return curveAtDate(snapshot,b,addMonths(snapshot.t,horizonMonths));
}
function repricing(b,pair){
 if(!pair?.before||!pair?.current||b==="BOC")return null;
 const changes={};const curves={current:{},previous:{}};
 const targetDates={};
 for(const m of MONTHS){
   // Anchor BOTH snapshots to the date m months after the CURRENT snapshot.
   const fixedDate=addMonths(pair.current.t,m);
   const a=curveAtDate(pair.current,b,fixedDate);
   const p=curveAtDate(pair.before,b,fixedDate);
   targetDates[m]=new Date(fixedDate).toISOString().slice(0,10);
   curves.current[m]=a;curves.previous[m]=p;
   changes[m]=numeric(a)&&numeric(p)?Math.round((a-p)*100000)/100000:null;
 }
 return {bank:b,currency:CURRENCIES[b],source:sourceType(b),changes,curves,targetDates,
  latestAt:new Date(pair.current.t).toISOString(),
  previousAt:new Date(pair.before.t).toISOString(),
  elapsedDays:pair.elapsedDays};
}
function probabilities(r,b){
 if(b==="BOC"||b==="RBA")return r.probabilities_pct||null;
 const c=r.cumulative;
 return c?{hike:c.higher,hold:c.same,cut:c.lower}:null;
}
function meetingChange(b,pair,now=Date.now()){
 if(!pair?.before||!pair?.current)return {reason:pair?.reason||"Kein Wochenvergleich"};
 const current=pair.current.rows.filter(r=>Date.parse(r.meeting_date+"T00:00:00Z")>=now-ONE_DAY);
 const latest=current[0];
 if(!latest)return {reason:"Kein zukünftiges Meeting im aktuellen Snapshot"};
 const past=pair.before.rows.find(r=>r.meeting_date===latest.meeting_date);
 if(!past)return {reason:"Dasselbe Meeting im Vergleichssnapshot nicht vorhanden"};
 const a=probabilities(latest,b),p=probabilities(past,b);
 if(!a||!p)return {reason:"Wahrscheinlichkeiten unvollständig"};
 const delta={};
 for(const key of ["hike","hold","cut"]){
  if(!numeric(a[key])||!numeric(p[key]))return {reason:"Fehlende Quellwerte"};
  delta[key]=a[key]-p[key];
 }
 return {bank:b,meetingDate:latest.meeting_date,source:sourceType(b),
  current:a,previous:p,delta,latestAt:new Date(pair.current.t).toISOString(),
  previousAt:new Date(pair.before.t).toISOString()};
}
const ONE_DAY=DAY;
function build(data,now=Date.now(),weeks=1){
 if(!WEEKS.includes(weeks))throw new Error("Unzulässiger Zeitraum");
 const grouped=makeSourceHistory(data),pairs={},rates={},meetings={};
 for(const b of BANKS){
   pairs[b]=weekPair(grouped[b],now,weeks);
   rates[b]=repricing(b,pairs[b]);
   meetings[b]=meetingChange(b,pairs[b],now);
 }
 const entries=Object.values(rates).filter(Boolean);
 const rankings=Object.fromEntries(MONTHS.map(m=>{
   const valid=entries.filter(x=>numeric(x.changes[m])).sort((a,b)=>b.changes[m]-a.changes[m]);
   const hawkish=valid.find(x=>x.changes[m]>0)||null;
   const dovish=[...valid].reverse().find(x=>x.changes[m]<0)||null;
   return [m,{top:hawkish,bottom:dovish,coverage:valid.length}];
 }));
 return {grouped,pairs,rates,meetings,rankings,now,weeks};
}
function sortedFxChanges(pairs,rates,month){
 return pairs.map(pair=>({pair,change:relative(pair,rates,month)}))
   .sort((a,b)=>{
     const av=numeric(a.change),bv=numeric(b.change);
     if(av!==bv)return av?-1:1;
     if(!av)return a.pair.localeCompare(b.pair);
     const diff=Math.abs(b.change)-Math.abs(a.change);
     return diff||a.pair.localeCompare(b.pair);
   });
}
function relative(pair,rates,month){
 const a=CURRENCIES_TO_BANK[pair.slice(0,3)],b=CURRENCIES_TO_BANK[pair.slice(3)];
 const x=rates[a]?.changes[month],y=rates[b]?.changes[month];
 return numeric(x)&&numeric(y)?x-y:null;
}
const CURRENCIES_TO_BANK=Object.fromEntries(Object.entries(CURRENCIES).map(([k,v])=>[v,k]));
return {BANKS,MONTHS,WEEKS,CURRENCIES,DAY,addMonths,snapshotRows,makeSourceHistory,weekPair,curveAt,curveAtDate,repricing,meetingChange,build,relative,sortedFxChanges,sourceType};
});
