const E=require("../engine/engine.js"),D=require("../data/companies.json"),out={};
for(const [s,co] of Object.entries(D.companies)){const r=E.analyse(co,D.years),L=r.latest,S=L.score;
out[s]={cewis:S.total,pillars:S.pillars,health:S.health,eq:S.earningsQuality,flagPoints:S.flagPoints,z:L.m.z,m:L.beneish.m,f:L.piotroski.score,icr:L.m.icr,debtEbitda:L.m.debtEbitda,roce:L.m.roce,action:r.recommendation.action,band:r.recommendation.label,inputs:S.inputs,flags:L.flags.map(f=>f.id+":"+f.weight)};}
require("fs").writeFileSync(__dirname+"/../workbook/engine_output.json",JSON.stringify(out,null,1));console.log(Object.keys(out).map(k=>k+" "+out[k].cewis.toFixed(2)).join(" | "))
