"use strict";
function mountObservatory(root,data,Plotly){
const $ = id => root.getElementById(id);
let webGL;
function supports3D(){
  if(webGL!==undefined)return webGL;
  try{
    const canvas=document.createElement("canvas");
    const ctx=canvas.getContext("webgl")||canvas.getContext("experimental-webgl");
    webGL=Boolean(ctx);
    ctx?.getExtension("WEBGL_lose_context")?.loseContext();
  }catch{webGL=false;}
  return webGL;
}
function configure3D(select,value,fallback,note){
  if(!$(select)||supports3D())return;
  const control=$(select);
  for(const opt of control.options)if(opt.value===value)opt.disabled=true;
  if(control.value===value)control.value=fallback;
  $(note).hidden=false;
}
const cobalt="#173CCB", red="#EF382D", paleBlue="#C8D6FF", paleRed="#FFC6BF", grid="#D7DEEF";
const colors=[cobalt,paleBlue,red,paleRed];
const fmt=(n,d=2)=>Number.isFinite(n)?n.toFixed(d):"—";
const escapeText=s=>String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"})[c]);
const axis=title=>({title:{text:title},gridcolor:grid,zerolinecolor:grid,automargin:true});
const config={responsive:true,displaylogo:false,scrollZoom:false,toImageButtonOptions:{format:"png",scale:2}};
function chart(id,traces,options={}){
  return Plotly.react($(id),traces,{
    paper_bgcolor:"#FAF9F5",plot_bgcolor:"#FAF9F5",font:{color:"#17203D",family:"Helvetica Neue, Helvetica, Arial, sans-serif",size:12},
    margin:{l:65,r:24,t:35,b:58},legend:{orientation:"h",y:1.04,yanchor:"bottom"},hoverlabel:{bgcolor:"#FAF9F5"},
    ...options
  },{...config,toImageButtonOptions:{...config.toImageButtonOptions,filename:"pmi-"+id}});
}
const set=(id,items)=>{$(id).replaceChildren(...items.map(value=>new Option(value,value)));};
const listen=(ids,fn)=>ids.forEach(id=>$(id)?.addEventListener("change",fn));
let selected="", hop=false, imported={};
const classes=["IfcFooting","IfcColumn","IfcBeam","IfcSlab"];
const statLine=(n,e)=>n.length+" visible elements · "+e.length+" visible contacts";
function resetGraphFilters(){
  const compare=$("revisionCompare").value;
  if(compare!=="off")$("revision").value=compare;
  $("revision").disabled=compare!=="off";
  const nodes=data.bim[$("revision").value].nodes;
  for(const [id,col] of [["storey",3],["ifc",2],["material",4]]){
    const previous=$(id).value, options=["All",...new Set(nodes.map(n=>n[col]))];
    set(id,options);
    if(options.includes(previous))$(id).value=previous;
  }
  selected="";hop=false;renderGraph();
}
async function renderGraph(){
  const ver=$("revision").value, model=data.bim[ver], three=$("graphView").value==="3D";
  const comparison=$("revisionCompare").value, changes=data.revisions[comparison]||{};
  const label=n=>changes[n[0]]?.status||"Unchanged";
  const details=n=>{
    const change=changes[n[0]];
    return change?.status==="Slab role revised"?change.status+" · "+change.oldRole+" → "+change.newRole:label(n);
  };
  $("revisionSummary").textContent=comparison==="V2"?
    "V1 → V2 · 30 modified elements (3 direct dimension revisions and 27 interface geometry revisions).":
    comparison==="V3"?"V1 → V3 · 30 added elements and one retained slab (L03-S) reclassified from ROOF to FLOOR.":"";
  let nodes=model.nodes.filter(n=>[["storey",3],["ifc",2],["material",4]].every(([id,i])=>$(id).value==="All"||n[i]===$(id).value));
  if(!nodes.some(n=>n[0]===selected)){selected="";hop=false;}
  if(hop&&selected){
    const peers=new Set([selected]);
    model.edges.forEach(([a,b])=>{if(a===selected)peers.add(b);if(b===selected)peers.add(a);});
    nodes=nodes.filter(n=>peers.has(n[0]));
  }
  $("hop").disabled=!selected;
  $("hop").textContent=hop?"Show filtered graph":"Show one hop";
  const byID=new Map(nodes.map(n=>[n[0],n]));
  const edges=model.edges.filter(([a,b])=>byID.has(a)&&byID.has(b));
  const type=three?"scatter3d":"scatter";
  const coords=ns=>three?{x:ns.map(n=>n?.[6]),y:ns.map(n=>n?.[7]),z:ns.map(n=>n?.[8])}
    :{x:ns.map(n=>n?n[6]+n[7]*.34:null),y:ns.map(n=>n?.[8])};
  const trace=[{type,mode:"lines",...coords(edges.flatMap(([a,b])=>[byID.get(a),byID.get(b),null])),
    line:{color:"#7186BD",width:three?2:1},hoverinfo:"skip",name:"Face contacts",showlegend:false}];
  const styles=comparison==="off"?classes.map((cls,i)=>[cls.replace("Ifc",""),colors[i],"circle",n=>n[2]===cls]):[
    ["Unchanged",paleBlue,"circle"],["Dimension revised",red,"diamond"],
    ["Interface geometry revised",cobalt,"circle"],["Added",cobalt,"circle"],["Slab role revised",red,"diamond"]
  ].map(([name,color,symbol])=>[name,color,symbol,n=>label(n)===name]);
  styles.forEach(([name,color,symbol,match])=>{
    const group=nodes.filter(match);
    if(group.length)trace.push({type,mode:"markers",name,...coords(group),
      marker:{color,symbol,size:group.map(n=>n[0]===selected?13:symbol==="diamond"?10:three?5:8),line:{color:"#27376B",width:1}},
      customdata:group.map(n=>[...n,comparison==="off"?"":details(n)]),
      hovertemplate:"<b>%{customdata[0]}</b> · %{customdata[2]}<br>%{customdata[3]} · %{customdata[4]}<br>%{customdata[5]:.3f} m³<br>ID %{customdata[1]}<br>%{customdata[9]}<extra></extra>"});
  });
  const n=byID.get(selected);
  $("nodeDetail").textContent=n?statLine(nodes,edges)+" | "+n[0]+" · "+n[1]+" · "+fmt(n[5],3)+" m³ · "+model.edges.filter(e=>e[0]===selected||e[1]===selected).length+" total face contacts"+(comparison==="off"?"":" · "+details(n)):
    statLine(nodes,edges)+" · "+fmt(model.summary.represented_net_m3,3)+" m³ net in "+ver+" · Select an element to inspect its identity.";
  await chart("graph",trace,three?{uirevision:ver+three,margin:{l:10,r:10,t:42,b:5},scene:{
    xaxis:axis("X · m"),yaxis:axis("Y · m"),zaxis:axis("Z · m"),aspectmode:"data",camera:{eye:{x:1.52,y:1.65,z:1.13}}}}:
    {uirevision:ver+three,xaxis:axis("Oblique projection · m"),yaxis:{...axis("Elevation · m"),scaleanchor:"x"}});
  $("graph").removeAllListeners?.("plotly_click");
  $("graph").on("plotly_click",event=>{const row=event.points[0]?.customdata;if(row){selected=row[0];renderGraph();}});
}
function renderTraining(){
  const run=$("run").value, list=data.histories[run]||imported.training?.rows, external=!data.histories[run];
  const base="Held-out experiment";
  $("architecture").hidden=external;
  if(!external)$("architectureLayers").textContent=data.architecture.map((width,i)=>i===1||i===2?width+" · ReLU":width).join(" → ");
  const series=(rows,name,index,color,dash="solid")=>({name,x:rows.map(r=>r[0]),y:rows.map(r=>r[index]),mode:"lines",line:{color,dash,width:2},hovertemplate:"Epoch %{x}<br>MSE %{y:.5f}"});
  const traces=[series(list,"Fit",1,cobalt),series(list,"Validation",2,red)];
  if(run!==base&&$("compare").checked)traces.push(series(data.histories[base],"Held-out fit",1,cobalt,"dot"),series(data.histories[base],"Held-out validation",2,red,"dot"));
  const best=list.reduce((a,b)=>a[2]<=b[2]?a:b);
  $("lossDetail").textContent=(external?"Imported · unverified":"Saved loss history")+" · "+list.length+" epochs logged · minimum validation MSE "+fmt(best[2],5)+" at epoch "+best[0]+".";
  chart("loss",traces,{xaxis:axis("Epoch"),yaxis:{...axis("MSE · scaled target"),type:$("scale").value},
    shapes:[{type:"line",x0:best[0],x1:best[0],yref:"paper",y0:0,y1:1,line:{color:"#EF382D99",dash:"dot"}}]});
}
function renderRegression(){
  const name=$("evaluation").value, model=$("estimator").value.toLowerCase(), col=["mlp","ridge","mean"].indexOf(model)+2;
  const rows=data.evaluations[name]||imported.predictions?.rows;
  const actual=rows.map(r=>r[1]), predicted=rows.map(r=>r[col]), errors=predicted.map((p,i)=>p-actual[i]);
  const three=$("regressionView").value==="3d";
  badge("regressionBadge",data.evaluations[name]?"Verified predictions":"Imported · unverified",data.evaluations[name]?"":"external");
  const avg=actual.reduce((a,b)=>a+b)/actual.length;
  const sum=values=>values.reduce((a,b)=>a+b,0);
  const sse=sum(errors.map(e=>e**2)), sst=sum(actual.map(a=>(a-avg)**2));
  const fold=data.foldStats[name]?.[model];
  const values=fold?[fold[0],fold[2],fold[4]]:[sum(errors.map(Math.abs))/rows.length,Math.sqrt(sse/rows.length),sst?1-sse/sst:NaN];
  $("diagnosticMetrics").textContent=(data.evaluations[name]?"":"Imported · unverified | ")+(fold?"Mean across folds":"Selected rows")+" · n = "+rows.length+" · MAE "+fmt(values[0])+" · RMSE "+fmt(values[1])+" · R² "+fmt(values[2],3);
  const limits=[Math.min(...actual,...predicted),Math.max(...actual,...predicted)];
  const hover=rows.map(r=>escapeText("Row "+r[0]+(r[5]?" · repeat "+r[5]+" / fold "+r[6]:"")));
  const type=three?"scatter3d":"scatter";
  const traces=[{type,x:limits,y:limits,...(three?{z:[0,0]}:{}),mode:"lines",
    line:{color:"#69799D",width:three?4:2,dash:"dash"},hoverinfo:"skip",showlegend:false}];
  if(three){
    traces.push({
      type,mode:"lines",x:actual.flatMap(v=>[v,v,null]),y:predicted.flatMap(v=>[v,v,null]),
      z:errors.flatMap(v=>[0,v,null]),line:{color:"#A7B3D2",width:2},hoverinfo:"skip",showlegend:false
    });
  }
  const groups=three?[
    {name:"Underestimates",color:cobalt,match:e=>e<0},
    {name:"Overestimates",color:red,match:e=>e>0},
    {name:"Exact matches",color:"#4D5874",match:e=>e===0}
  ]:[{name:"Predictions",color:cobalt,match:()=>true}];
  for(const group of groups){
    const indices=errors.flatMap((e,i)=>group.match(e)?[i]:[]);
    if(!indices.length)continue;
    traces.push({type,mode:"markers",name:group.name,
      x:indices.map(i=>actual[i]),y:indices.map(i=>predicted[i]),...(three?{z:indices.map(i=>errors[i])}:{}),
      text:indices.map(i=>hover[i]),customdata:indices.map(i=>errors[i]),
      marker:{color:group.color,size:three?5:9,opacity:.85},
      hovertemplate:"%{text}<br>Observed %{x:.2f}<br>Predicted %{y:.2f}<br>Residual %{customdata:+.2f}<extra></extra>"});
  }
  const bound=Math.max(...errors.map(Math.abs))||1;
  const sharedRange=limits[0]===limits[1]?[limits[0]-1,limits[1]+1]:limits;
  $("fitDetail").textContent=three?"Drag to rotate. Height shows signed error. The dashed line marks perfect predictions.":
    "Observed and predicted ProjDura. Dashed line marks equality.";
  chart("fit",traces,three?{
    uirevision:"regression-3d",margin:{l:8,r:8,b:12,t:44},
    scene:{
      xaxis:{...axis("Observed ProjDura"),range:sharedRange},
      yaxis:{...axis("Predicted ProjDura"),range:sharedRange},
      zaxis:{...axis("Residual"),range:[-bound*1.1,bound*1.1]},
      camera:{eye:{x:1.55,y:1.7,z:.95}},aspectmode:"manual",aspectratio:{x:1,y:1,z:.9}
    }
  }:{xaxis:axis("Observed ProjDura"),yaxis:axis("Predicted ProjDura"),showlegend:false});
  chart("residual",[{x:errors,type:"histogram",marker:{color:paleRed,line:{color:"#A12820",width:1}},hovertemplate:"Residual bin %{x}<br>Count %{y}<extra></extra>"}],
    {xaxis:axis("Residual · ProjDura"),yaxis:axis("Count"),showlegend:false});
}
function renderValidationSummary(){
  const repeated=data.foldStats["Repeated 3 × 5-fold validation"];
  $("validationRows").replaceChildren(...["mlp","ridge","mean"].map(model=>{
    const held=data.heldOutMetrics[model], row=document.createElement("tr");
    for(const value of [({mlp:"MLP",ridge:"Ridge",mean:"Mean"})[model],fmt(held.MAE),fmt(held.RMSE),fmt(held.R2,3),
      ...[0,2,4].map((i)=>fmt(repeated[model][i],i===4?3:2)+" ± "+fmt(repeated[model][i+1],i===4?3:2))]){
      const cell=document.createElement("td");
      cell.textContent=value;
      row.append(cell);
    }
    return row;
  }));
}
function badge(id,text,style=""){const el=$(id);el.textContent=text;el.className="badge "+style;}
function renderPredictions3D(){
  const name=$("evaluation3d").value;
  const verified=Object.hasOwn(data.evaluations,name);
  const rows=verified?data.evaluations[name]:imported.predictions.rows;
  if(!supports3D()){
    const actual=rows.map(r=>r[1]);
    chart("predictions3d",["MLP","Ridge","Mean baseline"].map((model,i)=>({
      type:"scatter",mode:"markers",name:model,x:actual,y:rows.map(r=>r[i+2]),
      marker:{color:[cobalt,red,paleBlue][i],size:8,line:{color:"#27376B",width:1}}
    })),{xaxis:axis("Observed ProjDura"),yaxis:axis("Predicted ProjDura")});
    badge("predictions3dBadge",verified?"Verified predictions":"Imported · unverified",verified?"":"external");
    $("predictions3dDetail").textContent="WebGL is unavailable. Showing the saved predictions in 2D.";
    return;
  }
  const models=["MLP","Ridge","Mean baseline"];
  const palette=[cobalt,red,paleBlue];
  const values=rows.flatMap(row=>row.slice(1,5));
  const limits=[Math.min(...values),Math.max(...values)];
  const traces=[];
  models.forEach((model,i)=>{
    traces.push({
      type:"scatter3d",mode:"lines",x:limits,y:limits,z:[i,i],
      line:{color:"#69799D",width:2,dash:"dash"},legendgroup:model,showlegend:false,hoverinfo:"skip"
    },{
      type:"scatter3d",mode:"markers",name:model,legendgroup:model,
      x:rows.map(r=>r[1]),y:rows.map(r=>r[i+2]),z:rows.map(()=>i),
      marker:{color:palette[i],size:5,symbol:["circle","diamond","square"][i],line:{color:"#27376B",width:1}},
      customdata:rows.map(r=>[escapeText(r[0]),r[i+2]-r[1],r[5]||"—",r[6]||"—"]),
      hovertemplate:"<b>"+model+"</b> · row %{customdata[0]}<br>Observed %{x:.2f}<br>Predicted %{y:.2f}<br>Residual %{customdata[1]:+.2f}<br>Repeat %{customdata[2]} · fold %{customdata[3]}<extra></extra>"
    });
  });
  badge("predictions3dBadge",verified?"Verified predictions":"Imported · unverified",verified?"":"external");
  $("predictions3dDetail").textContent=rows.length+" prediction rows per estimator · dashed lines mark equality · ProjDura unit unverified."+
    (verified?"":" Imported source: "+imported.predictions.source);
  chart("predictions3d",traces,{
    uirevision:"duration-3d",
    margin:{l:8,r:8,b:12,t:44},
    scene:{
      xaxis:axis("Observed ProjDura"),yaxis:axis("Predicted ProjDura"),
      zaxis:{...axis("Estimator"),tickmode:"array",tickvals:[0,1,2],ticktext:models,range:[-.35,2.35]},
      camera:{eye:{x:1.55,y:1.55,z:1.1}},aspectmode:"manual",aspectratio:{x:1,y:1,z:.8}
    }
  });
}
function renderFlow(){
  const flow=imported.dataset||data.dataset;
  badge("datasetBadge",imported.dataset?"Imported · unverified":"Verified counts",imported.dataset?"external":"");
  $("datasetDetail").textContent=imported.dataset?"Local import: "+flow.source:
    "Mendeley held-out experiment. Zero exact duplicates removed. Pr29 occurs under a repeated project identifier. Cost features were excluded. Cambridge and Ghent feasibility evidence is separate from this split.";
  chart("flow",[{type:"sankey",arrangement:"snap",node:{label:flow.nodes.map(escapeText),pad:24,thickness:18,color:[paleBlue,paleBlue,cobalt,paleRed,cobalt,red]},
    link:{source:flow.links.map(r=>r[0]),target:flow.links.map(r=>r[1]),value:flow.links.map(r=>r[2]),color:"#173CCB3D"},
    valueformat:",.0f",valuesuffix:" rows"}],{margin:{l:20,r:25,t:30,b:28}});
}
function rankActivities(acts,edges){
  const rank=new Map(acts.map(a=>[a.activity_id,0]));
  for(let i=0;i<acts.length;i++){
    let changed=false;
    for(const d of edges){
      const k=d.successor_id,start=rank.get(d.predecessor_id)+1;
      if(start>rank.get(k)){rank.set(k,start);changed=true;}
    }
    if(!changed)return rank;
  }
  throw Error("Dependencies must form a directed acyclic graph.");
}
function renderSchedule(){
  const name=$("schedulePicker").value, mode=$("scheduleView").value;
  const three=mode==="dag3d", network=three||mode==="dag";
  const zone=$("scheduleZone").value;
  $("scheduleZone").disabled=network;
  const s=data.schedules[name]||imported.schedule.schedule, ext=!data.schedules[name];
  const acts=s.activities, edges=s.dependencies, proof=s.proof||{}, cpm=s.cpm||{};
  const critical=a=>a.baseline?.cpm_critical===true;
  const alias=a=>escapeText(a.reference_id||a.activity_id);
  badge("scheduleBadge",ext?"Imported controlled fixture · unverified":"Controlled fixture · verified export",ext?"external":"example");
  $("scheduleMetrics").textContent=acts.length+" activities · "+edges.length+" dependencies · CPM "+(cpm.makespan_minutes??"—")+" min · CP-SAT "+(proof.project_makespan_minutes??"—")+" min · "+(proof.solver_status||"status unavailable");
  $("scheduleDetail").textContent=(ext?imported.schedule.source:name+" · Stage 5.4B rehearsal")+" | "+s.project_id+
    " · Controlled inputs. Critical flags come from saved CPM output. "+
    (three?"Drag to rotate. Arrows point from predecessor to successor. The vertical levels show CPM criticality.":network?
      "Arrows point from predecessor to successor.":"Timeline timestamps display "+zone+".");
  if(!network){
    const format=new Intl.DateTimeFormat("en-GB",{timeZone:zone,day:"2-digit",month:"short",
      year:"numeric",hour:"2-digit",minute:"2-digit",hourCycle:"h23",timeZoneName:"short"});
    const rows=acts.flatMap(a=>{
      const t=a[mode];if(!t?.start||!t?.finish)return [];
      return (t.segments?.length?t.segments:[[t.start,t.finish]]).map(([start,end])=>({a,start:Date.parse(start),end:Date.parse(end)}));
    });
    const trace=[true,false].map(flag=>{
      const group=rows.filter(r=>critical(r.a)===flag);
      return {type:"bar",orientation:"h",name:flag?"CPM critical":"Other activity",y:group.map(r=>alias(r.a)),
        base:group.map(r=>r.start),x:group.map(r=>r.end-r.start),marker:{color:flag?red:paleBlue,line:{color:flag?"#A12820":cobalt,width:1}},customdata:group.map(r=>[format.format(r.start),format.format(r.end)]),
        hovertemplate:"%{y}<br>%{customdata[0]}<br>→ %{customdata[1]}<extra></extra>"};
    });
    const first=Math.min(...rows.map(r=>r.start)), last=Math.max(...rows.map(r=>r.end));
    const hours=[1,3,6,12,24,48,72,168].map(h=>h*3600000);
    const step=hours.find(h=>(last-first)/h<=6)??Math.ceil((last-first)/6/3600000)*3600000;
    const ticks=rows.length?Array.from({length:Math.floor(last/step)-Math.ceil(first/step)+1},(_,i)=>(Math.ceil(first/step)+i)*step):[];
    chart("schedulePlot",trace,{barmode:"overlay",xaxis:{...axis(zone),type:"date",tickmode:"array",tickvals:ticks,ticktext:ticks.map(t=>format.format(t))},yaxis:{...axis(""),autorange:"reversed",type:"category"},
      annotations:rows.length?[]:[{xref:"paper",yref:"paper",x:.5,y:.5,text:"Saved timestamps unavailable",showarrow:false}]});
    return;
  }
  const rank=rankActivities(acts,edges), pos=new Map(), slots=new Map();
  acts.forEach(a=>{
    const x=rank.get(a.activity_id), key=three?x+":"+critical(a):x, slot=slots.get(key)||0;
    slots.set(key,slot+1);
    pos.set(a.activity_id,[x,three?(slot%2?1:-1)*Math.ceil(slot/2):-slot,Number(critical(a))]);
  });
  const lines=edges.map(d=>[pos.get(d.predecessor_id),pos.get(d.successor_id)]);
  const annotations=three?[]:lines.map(l=>({x:l[0][0]+(l[1][0]-l[0][0])*.72,y:l[0][1]+(l[1][1]-l[0][1])*.72,
    ax:l[0][0]+(l[1][0]-l[0][0])*.61,ay:l[0][1]+(l[1][1]-l[0][1])*.61,axref:"x",ayref:"y",xref:"x",yref:"y",
    text:"",showarrow:true,arrowhead:2,arrowcolor:"#4F6294",arrowwidth:1.4}));
  const type=three?"scatter3d":"scatter";
  const coordinates=points=>({x:points.map(p=>p?.[0]??null),y:points.map(p=>p?.[1]??null),
    ...(three?{z:points.map(p=>p?.[2]??null)}:{})});
  const between=([a,b],t)=>a.map((v,i)=>v+(b[i]-v)*t);
  const segments=lines.flatMap(line=>{
    if(!three)return [...line,null];
    const tip=between(line,.77);
    const base=between(line,.77-.18/(line[1][0]-line[0][0]));
    return [...line,null,[base[0],base[1]-.15,base[2]],tip,[base[0],base[1]+.15,base[2]],null];
  });
  const byID=new Map(acts.map(a=>[a.activity_id,alias(a)]));
  const trace=[{type,...coordinates(segments),mode:"lines",line:{color:"#7186BD",width:three?3:1},hoverinfo:"skip",showlegend:false},
    {type,...coordinates(lines.map(l=>between(l,.5))),mode:"markers",marker:{size:three?4:13,opacity:three?.55:.13,color:three?cobalt:paleBlue},
      text:edges.map(d=>byID.get(d.predecessor_id)+" → "+byID.get(d.successor_id)+"<br>"+
        escapeText([d.relation,d.rule_id,d.lag_minutes!=null?d.lag_minutes+" min "+(d.lag_basis||""):"",d.condition].filter(Boolean).join(" · "))),
      hovertemplate:"%{text}<extra>Dependency</extra>",showlegend:false}];
  for(const flag of [true,false]){
    const group=acts.filter(a=>critical(a)===flag);
    trace.push({type,...coordinates(group.map(a=>pos.get(a.activity_id))),mode:"markers+text",
      marker:{color:flag?red:paleBlue,size:11,line:{color:flag?"#A12820":cobalt,width:1}},text:group.map(alias),textposition:"top center",name:flag?"CPM critical":"Other activity",
      customdata:group.map(a=>[escapeText(a.kind||""),a.baseline?.working_minutes??"—"]),
      hovertemplate:"<b>%{text}</b><br>%{customdata[0]}<br>CPM working minutes %{customdata[1]}<extra></extra>"});
  }
  chart("schedulePlot",trace,three?{
    uirevision:"schedule-3d",
    margin:{l:8,r:8,b:12,t:44},
    scene:{
      xaxis:{...axis("Dependency depth"),dtick:1},
      yaxis:{...axis(""),showticklabels:false},
      zaxis:{...axis("CPM criticality"),tickmode:"array",tickvals:[0,1],ticktext:["Other","Critical"],range:[-.35,1.35]},
      camera:{eye:{x:1.04,y:1.88,z:.95}},
      aspectmode:"manual",aspectratio:{x:2.1,y:.95,z:.65}
    }
  }:{annotations,xaxis:{...axis("Dependency depth"),dtick:1},yaxis:{visible:false},margin:{l:30,r:34,t:42,b:52}});
}
const fixture={objectives:[["Net concrete · m³","min"],["Above-ground storeys","max"]],
  scenarios:Object.keys(data.bim).sort().map(v=>({id:v,values:[data.bim[v].summary.represented_net_m3,data.bim[v].summary.above_ground_storeys]}))};
function dominates(a,b,objectives){
  const delta=a.values.map((v,i)=>(v-b.values[i])*(objectives[i][1]==="min"?1:-1));
  return delta.every(v=>v<=0)&&delta.some(v=>v<0);
}
function renderPareto(){
  const p=imported.pareto||fixture, ext=Boolean(imported.pareto), obj=p.objectives;
  const front=p.scenarios.filter(b=>!p.scenarios.some(a=>dominates(a,b,obj)));
  const other=p.scenarios.filter(b=>!front.includes(b)), traces=[];
  for(const [group,efficient] of [[front,true],[other,false]]){
    if(!efficient&&!$("dominated").checked)continue;
    traces.push({x:group.map(a=>a.values[0]),y:group.map(a=>a.values[1]),text:group.map(a=>escapeText(a.id)),mode:group.length>35?"markers":"markers+text",textposition:"top center",
      marker:{color:efficient?cobalt:red,size:13,symbol:efficient?"diamond":"circle-open"},
      customdata:group.map(a=>obj.map(([key,dir],i)=>escapeText(key+" ("+dir+"): "+a.values[i])).join("<br>")),
      name:efficient?"Non-dominated":"Dominated",hovertemplate:"<b>%{text}</b><br>%{customdata}<extra></extra>"});
  }
  badge("paretoBadge",ext?"Imported · unverified":"Illustrative comparison · verified quantities",ext?"external":"example");
  $("paretoDetail").textContent=(ext?p.source:"V1–V3 illustrate a trade-off between net concrete and above-ground storeys. Native GH4 scenario exports are unavailable.")+
    " "+front.length+" of "+p.scenarios.length+" alternatives are non-dominated.";
  chart("front",traces,{xaxis:axis(escapeText(obj[0].join(" · "))),yaxis:axis(escapeText(obj[1].join(" · ")))});
}

const templates={
  training:{source:"Describe the run and its scaled target",rows:[[1,1.15,1.26],[2,.98,1.10]]},
  predictions:{source:"Describe the split and ProjDura target",rows:[[1,40,41,43,42,0,0],[2,50,48,47,42,0,0]]},
  dataset:{source:"Describe the counted cohort",nodes:["Raw","Accepted"],links:[[0,1,1]]},
  schedule:{source:"Describe the controlled fixture",schedule:{project_id:"EXAMPLE",real_project_eligible:false,activities:[{activity_id:"a",reference_id:"Activity A"}],dependencies:[]}},
  pareto:{source:"Describe the GH4 run, constraints and units",objectives:[["net_m3","min"],["clear_bay_area_m2","max"]],scenarios:[{id:"example",values:[12.32,31.36]}]}
};
function validate(kind,p){
  const check=(condition,message)=>{if(!condition)throw Error(message);};
  const array=(x,min,max)=>Array.isArray(x)&&x.length>=min&&x.length<=max;
  const text=x=>typeof x==="string"&&x.trim().length>0&&x.length<=1000;
  const num=Number.isFinite, int=Number.isInteger;
  const unique=x=>new Set(x).size===x.length;
  check(text(p?.source),"A source description is required.");
  if(kind==="training"){
    check(array(p.rows,1,20000)&&p.rows.every((r,i)=>array(r,3,3)&&r.every(num)&&int(r[0])&&r[0]>0&&r[1]>=0&&r[2]>=0&&(!i||r[0]>p.rows[i-1][0])),"Use increasing epochs and finite, nonnegative MSE values.");
  }else if(kind==="predictions"){
    check(array(p.rows,1,20000)&&p.rows.every(r=>array(r,7,7)&&text(String(r[0]))&&r.slice(1).every(num)&&r.slice(5).every(n=>int(n)&&n>=0)),"Use seven columns per prediction row.");
  }else if(kind==="dataset"){
    check(array(p.nodes,2,70)&&p.nodes.every(text)&&array(p.links,1,500)&&p.links.every(r=>array(r,3,3)&&r.every(int)&&r[0]>=0&&r[1]>=0&&r[0]<p.nodes.length&&r[1]<p.nodes.length&&r[2]>0),"Use valid node indices and positive integer flow counts.");
    rankActivities(p.nodes.map((_,i)=>({activity_id:i})),p.links.map(([predecessor_id,successor_id])=>({predecessor_id,successor_id})));
  }else if(kind==="schedule"){
    const s=p.schedule;
    check(s?.real_project_eligible===false&&text(s.project_id)&&array(s.activities,1,100)&&s.activities.every(a=>text(a?.activity_id))&&unique(s.activities.map(a=>a.activity_id)),"Supply a controlled schedule with unique activity ids and real_project_eligible=false.");
    const dates=(pair)=>array(pair,2,2)&&pair.every(v=>typeof v==="string"&&Number.isFinite(Date.parse(v)))&&Date.parse(pair[1])>=Date.parse(pair[0]);
    check(s.activities.every(a=>["baseline","optimized"].every(key=>!a[key]||(dates([a[key].start,a[key].finish])&&
      (a[key].segments===undefined||Array.isArray(a[key].segments)&&a[key].segments.every(dates))))),"Use valid start, finish and segment timestamps.");
    const ids=new Set(s.activities.map(a=>a.activity_id));
    check(array(s.dependencies,0,500)&&s.dependencies.every(d=>ids.has(d?.predecessor_id)&&ids.has(d?.successor_id)),"Each edge must reference existing activity ids.");
    rankActivities(s.activities,s.dependencies);
  }else{
    check(array(p.objectives,2,20)&&p.objectives.every(o=>array(o,2,2)&&text(o[0])&&["min","max"].includes(o[1]))&&unique(p.objectives.map(o=>o[0])),"Supply two or more unique objectives with min/max directions.");
    check(array(p.scenarios,1,1000)&&p.scenarios.every(s=>text(s?.id)&&array(s.values,p.objectives.length,p.objectives.length)&&s.values.every(num))&&unique(p.scenarios.map(s=>s.id)),"Supply unique scenarios with one finite value per objective.");
  }
}
function refreshSelectors(kind){
  const groups=[["run","training",data.histories],["evaluation","predictions",data.evaluations],["evaluation3d","predictions",data.evaluations],["schedulePicker","schedule",data.schedules]];
  for(const [id,type,built] of groups){
    if(!$(id))continue;
    const before=$(id).value,label="Imported · unverified",keys=Object.keys(built);
    if(imported[type])keys.push(label);
    set(id,keys);
    $(id).value=kind===type?label:keys.includes(before)?before:keys[0];
  }
}
function renderEvidence(){
  for(const [id,render] of [["loss",renderTraining],["fit",renderRegression],["predictions3d",renderPredictions3D],
    ["flow",renderFlow],["schedulePlot",renderSchedule],["front",renderPareto]])if($(id))render();
}
$("file")?.addEventListener("change",async()=>{
  const file=$("file").files[0], kind=$("importType").value;
  if(!file)return;
  try{
    if(file.size>5_000_000)throw Error("File exceeds the 5 MB limit.");
    const p=JSON.parse(await file.text());
    validate(kind,p);imported[kind]=p;refreshSelectors(kind);renderEvidence();
    $("importStatus").textContent="Loaded "+file.name+" · imported evidence is unverified.";
    $("importStatus").className="";
  }catch(error){$("importStatus").textContent=error.message;$("importStatus").className="error";}
  finally{$("file").value="";}
});
if($("schema"))$("schema").onclick=()=>{
  const kind=$("importType").value;
  const url=URL.createObjectURL(new Blob([JSON.stringify(templates[kind],null,2)],{type:"application/json"}));
  const link=document.createElement("a");link.href=url;link.download="pmi-"+kind+"-example.json";link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
if($("reset"))$("reset").onclick=()=>{imported={};refreshSelectors();renderEvidence();$("importStatus").className="";$("importStatus").textContent="Imports cleared.";};
if($("hop"))$("hop").onclick=()=>{hop=!hop;renderGraph();};
listen(["revision","revisionCompare"],resetGraphFilters);
listen(["storey","ifc","material","graphView"],renderGraph);
listen(["run","scale","compare"],renderTraining);
listen(["evaluation","estimator","regressionView"],renderRegression);
listen(["evaluation3d"],renderPredictions3D);
listen(["schedulePicker","scheduleView","scheduleZone"],renderSchedule);
listen(["dominated"],renderPareto);
refreshSelectors();
configure3D("graphView","3D","Elevation","graphFallback");
configure3D("regressionView","3d","2d","regressionFallback");
configure3D("scheduleView","dag3d","dag","scheduleFallback");
if($("graph"))resetGraphFilters();
if($("validationRows"))renderValidationSummary();
renderEvidence();
return {dispose(){
  for(const id of ["graph","loss","fit","residual","predictions3d","flow","schedulePlot","front"]){
    const element=$(id);
    if(element?.data)Plotly.purge(element);
  }
}};
}
