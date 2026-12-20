const test=require("node:test");
const assert=require("node:assert/strict");
const R=require("../dashboard/repricing.js");
const DAY=86400000;
function row(bank,t,meeting,rate,move,hike=50){
 return {bank,retrieved_at:new Date(t).toISOString(),meeting_date:meeting,
  implied_rate_pct:rate,incremental_expected_bps:move,
  cumulative:{higher:hike,same:100-hike,lower:0}};
}
test("seven-day baseline tolerates holidays, but not missing history",()=>{
 const now=Date.parse("2026-12-20T12:00:00Z");
 const latest=Date.parse("2026-12-18T12:00:00Z");
 const old=Date.parse("2026-12-11T12:00:00Z");
 const samples=[{t:old,rows:[]},{t:latest,rows:[]}];
 assert.equal(R.weekPair(samples,now).elapsedDays,7);
 assert.match(R.weekPair([{t:latest,rows:[]}],now).reason,/Kein Vergleichssnapshot/);
 assert.match(R.weekPair([{t:old,rows:[]}],now).reason,/Kein aktueller Snapshot/);
});
test("compute three and six month repricing in bp only for supported months",()=>{
 const t=Date.parse("2026-12-18T12:00:00Z"),old=t-7*DAY;
 const a=[row("FED",t,"2027-01-27",4.25,25),row("FED",t,"2027-03-17",4.5,25),row("FED",t,"2027-06-09",4.75,25),row("FED",t,"2027-07-28",4.8,5)];
 const b=[row("FED",old,"2027-01-27",4.1,10),row("FED",old,"2027-03-17",4.2,10),row("FED",old,"2027-06-09",4.3,10),row("FED",old,"2027-07-28",4.4,10)];
 const results=R.build({mainLatest:{retrieved_at:new Date(t).toISOString(),records:a},mainHistory:[...a,...b]},t+DAY);
 assert.ok(Math.abs(results.rates.FED.changes[3]-30)<1e-7);
 assert.ok(Math.abs(results.rates.FED.changes[6]-45)<1e-7);
 assert.equal(results.rates.FED.changes[12],null);
 assert.equal(results.meetings.FED.delta.hike,0);
});
test("match exactly same future meeting to compare probability, never meeting slot",()=>{
 const t=Date.parse("2026-12-18T12:00:00Z");
 const a=row("BOE",t,"2027-02-04",4.1,10,75);
 const b=row("BOE",t-7*DAY,"2027-01-20",4.1,10,20);
 const x=R.build({mainHistory:[a,b],mainLatest:{retrieved_at:a.retrieved_at,records:[a]}},t+DAY);
 assert.match(x.meetings.BOE.reason,/Dasselbe Meeting/);
});
test("prediction-market probabilities are separated from futures bp",()=>{
 const t=Date.parse("2026-12-18T12:00:00Z");
 const events=[{bank:"BOC",meeting_date:"2027-01-27",retrieved_at:new Date(t).toISOString(),
  probabilities_pct:{hike:30,hold:68,cut:2}},
  {bank:"BOC",meeting_date:"2027-01-27",retrieved_at:new Date(t-7*DAY).toISOString(),
  probabilities_pct:{hike:20,hold:79,cut:1}}];
 const x=R.build({bocHistory:events,bocLatest:{retrieved_at:events[0].retrieved_at,records:[events[0]]}},t+DAY);
 assert.equal(x.rates.BOC,null);
 assert.equal(x.meetings.BOC.delta.hike,10);
 assert.equal(x.meetings.BOC.source,"prediction_market");
});
test("no extrapolation after last priced meeting; FX null on missing leg",()=>{
 const t=Date.parse("2026-12-18T00:00:00Z");
 const rows=[row("FED",t,"2027-03-17",4,10)];
 assert.equal(R.curveAt({t,rows},"FED",6),null);
 assert.equal(R.relative("EURUSD",{ECB:{changes:{6:12}},FED:{changes:{6:4}}},6),8);
 assert.equal(R.relative("EURJPY",{ECB:{changes:{6:12}}},6),null);
});

test("ranking never labels a positive bp shift as dovish",()=>{
 const t=Date.parse("2026-12-18T12:00:00Z");
 const old=t-7*DAY;
 const a=[row("FED",t,"2027-01-27",4.25,25),row("FED",t,"2027-08-01",4.5,25)];
 const b=[row("FED",old,"2027-01-27",4.1,10),row("FED",old,"2027-08-01",4.2,10)];
 const results=R.build({mainLatest:{retrieved_at:new Date(t).toISOString(),records:a},mainHistory:[...a,...b]},t+DAY);
 assert.equal(results.rankings[6].top.bank,"FED");
 assert.equal(results.rankings[6].bottom,null);
});

test("selectable 1, 2, 3, 4, 6, 8 week windows pick the appropriate historical snapshot",()=>{
 const now=Date.parse("2026-12-20T12:00:00Z");
 const recent=now-2*DAY;
 const a=[1,2,3,4,6,8].map(w=>({t:recent-w*7*DAY,rows:[]}));
 a.push({t:recent,rows:[]});
 for(const w of [1,2,3,4,6,8]){
   const pair=R.weekPair(a,now,w);
   assert.equal(pair.weeks,w);
   assert.equal(pair.elapsedDays,w*7);
 }
 assert.equal(R.WEEKS.length,6);
 assert.match(R.weekPair(a,now,5).reason,/Ungültiger Rückblick/);
});
test("longer lookback never fabricates missing historical observations",()=>{
 const now=Date.parse("2026-12-20T12:00:00Z");
 const recent=now-2*DAY;
 const a=[{t:recent-7*DAY,rows:[]},{t:recent,rows:[]}];
 assert.equal(R.weekPair(a,now,1).elapsedDays,7);
 assert.match(R.weekPair(a,now,8).reason,/56 Tage/);
});

test("FX relative changes sorted by magnitude, not by positive sign",()=>{
 const rates={
  ECB:{changes:{3:12}},FED:{changes:{3:0}},
  BOE:{changes:{3:-30}},BOJ:{changes:{3:5}},
  RBNZ:{changes:{3:2}}
 };
 const actual=R.sortedFxChanges(["EURUSD","GBPUSD","EURJPY","NZDUSD","AUDCAD"],rates,3);
 assert.deepEqual(actual.map(x=>x.pair),["GBPUSD","EURUSD","EURJPY","NZDUSD","AUDCAD"]);
 assert.deepEqual(actual.map(x=>x.change),[-30,12,7,2,null]);
});

test("SNB March 2027: same calendar meeting reprices dovishly, no artificial +11.8bp",()=>{
 const now=Date.parse("2026-12-20T12:00:00Z");
 const current=Date.parse("2026-12-18T12:37:18Z");
 const previous=Date.parse("2026-12-11T23:21:49Z");
 const old=row("SNB",previous,"2027-03-18",0.15,15.3,61.3);
 const latest=row("SNB",current,"2027-03-18",0.12,11.8,47.2);
 const result=R.build({
  mainLatest:{retrieved_at:latest.retrieved_at,records:[latest]},
  mainHistory:[old,latest]
 },now,1);
 assert.ok(Math.abs(result.rates.SNB.changes[3]-(-3.5))<1e-8);
 assert.equal(result.rates.SNB.targetDates[3],"2027-03-18");
 assert.ok(Math.abs(result.meetings.SNB.delta.hike+14.1)<1e-8);
 assert.equal(R.curveAt({t:previous,rows:[old]},"SNB",3),0);
 assert.equal(R.curveAtDate({t:previous,rows:[old]},"SNB",
   R.addMonths(current,3)),15.3);
});

test("calendar-aligned step curves do not invent rates between meetings",()=>{
 const old=Date.parse("2026-12-11T12:00:00Z");
 const current=Date.parse("2026-12-18T12:00:00Z");
 const next="2027-03-18";
 const oldRow=row("SNB",old,next,0.15,15.3);
 const newer=row("SNB",current,next,0.12,11.8);
 const targetBefore=Date.parse("2027-03-17T00:00:00Z");
 const targetAt=Date.parse("2027-03-18T00:00:00Z");
 assert.equal(R.curveAtDate({t:old,rows:[oldRow]},"SNB",targetBefore),0);
 assert.equal(R.curveAtDate({t:old,rows:[oldRow]},"SNB",targetAt),15.3);
 assert.equal(R.curveAtDate({t:current,rows:[newer]},"SNB",targetAt),11.8);
 assert.equal(R.curveAtDate({t:current,rows:[newer]},"SNB",
   Date.parse("2027-06-18T00:00:00Z")),null);
});

test("shared calendar horizon avoids mismatched meeting sets",()=>{
 const current=Date.parse("2026-12-18T12:00:00Z");
 const old=current-7*DAY;
 const a=[row("ECB",current,"2027-01-21",2.0,10),row("ECB",current,"2027-03-18",2.2,15)];
 const b=[row("ECB",old,"2027-01-21",2.0,15),row("ECB",old,"2027-03-18",2.3,20)];
 const result=R.build({mainLatest:{retrieved_at:new Date(current).toISOString(),records:a},
   mainHistory:[...a,...b]},current+DAY);
 assert.equal(result.rates.ECB.changes[3],-10);
 assert.equal(result.rates.ECB.curves.current[3],25);
 assert.equal(result.rates.ECB.curves.previous[3],35);
});
