const E = require("../engine/engine.js");
const D = require("../data/companies.json");
const fmt=(x,d=2)=>x==null?"-":(+x).toFixed(d);
for (const [s, co] of Object.entries(D.companies)) {
  const r = E.analyse(co, D.years), L = r.latest, S = L.score;
  console.log(`\n== ${s}  CEWIS ${fmt(S.total,1)} [${S.band.label}] -> ${r.recommendation.action} ${r.recommendation.overrides.join(";")}`);
  console.log("pillars", Object.fromEntries(Object.entries(S.pillars).map(([k,v])=>[k,fmt(v,0)])), "health",fmt(S.health,0),"EQ",fmt(S.earningsQuality,0),"forensic",S.forensicLevel,S.flagPoints);
  const m=L.m; console.log(`ICR ${fmt(m.icr,1)} D/EBITDA ${fmt(m.debtEbitda)} D/E ${fmt(m.de)} CFO/D ${fmt(m.cfoDebt)} ROCE ${fmt(m.roce*100,1)} (src ${co.annual.roce_src[11]}) Z'' ${fmt(m.z)} ${m.zZone} M ${fmt(L.beneish.m)} ${L.beneish.zone} F ${L.piotroski.score}`);
  L.flags.forEach(f=>console.log("  flag",f.id,f.weight,f.title,"|",f.evidence));
  L.triggers.forEach(t=>console.log("  trig",t));
  L.anomalies.forEach(a=>console.log("  anom",a.adverse?"ADV":"fav",a.label,fmt(a.value,3),"med",fmt(a.median,3),"z",fmt(a.z,1)));
  console.log("  trend", r.scores.map((x,i)=>x?D.years[i].slice(2)+":"+x.total.toFixed(0):null).filter(Boolean).join(" "));
}
