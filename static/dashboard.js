"use strict";
const $ = id => document.getElementById(id);
const canvas = $("frame"), ctx = canvas.getContext("2d");
const names = ["Normal","Crowd","Restricted zone","Possible fall"];
const colors = ["#8ef0b2","#ffd282","#ff5555","#ff727e"];
let state, draft, dirty = false, drawing = false, first, feedback = "", lastSession;
const clock = n => (n ?? 0).toFixed(1) + " s";
function validBox(box) {
  return Array.isArray(box) && box.length === 4 && box.every(Number.isFinite) && box[2] > box[0] && box[3] > box[1];
}
function overlap(a,b) {
  const area=Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))*Math.max(0,Math.min(a[3],b[3])-Math.max(a[1],b[1]));
  const union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-area;
  return union>0?area/union:0;
}
function paint(s, img) {
  canvas.width = s.width || 800; canvas.height = s.height || 450;
  const w=canvas.width,h=canvas.height;
  ctx.fillStyle="#12252a"; ctx.fillRect(0,0,w,h);
  if(img) ctx.drawImage(img,0,0,w,h);
  else if(s.demo){
    ctx.fillStyle="#233b40";ctx.fillRect(0,h*.63,w,h*.37);
    ctx.fillStyle="#30464d";ctx.fillRect(w*.70,h*.20,w*.21,h*.60);
    ctx.strokeStyle="#749092";ctx.lineWidth=2;ctx.strokeRect(w*.70,h*.20,w*.21,h*.60);
    ctx.fillStyle="#c5d6d5";ctx.font="15px monospace";ctx.fillText("LAB ENTRY",w*.74,h*.17);
    ctx.fillText("SCRIPTED REPLAY",18,28);
  }
  const z=dirty?draft:s.config.zone;
  if(z){
    const [a,b,c,d]=z;
    const occupied=!dirty && (s.people || []).some(p=>p.zone || p.label===2);
    ctx.fillStyle=occupied?"rgba(255,55,55,.21)":"rgba(255,174,83,.12)";ctx.fillRect(a*w,b*h,(c-a)*w,(d-b)*h);
    ctx.strokeStyle=occupied?"#ff5555":"#ffb468";ctx.lineWidth=w/320;ctx.strokeRect(a*w,b*h,(c-a)*w,(d-b)*h);
  }
  if(first){ctx.fillStyle="#ffbb6e";ctx.beginPath();ctx.arc(first[0]*w,first[1]*h,5,0,2*Math.PI);ctx.fill()}
  const posePeople=(s.people || []).filter(p=>validBox(p.box));
  // Draw detector-only boxes separately; never assign them a track or event.
  const covered=new Set();
  for(const box of (s.crowd_boxes || [])){
    if(!validBox(box))continue;
    let best=-1,bestOverlap=.4;
    posePeople.forEach((p,i)=>{const score=overlap(box,p.box);if(!covered.has(i)&&score>=bestOverlap){best=i;bestOverlap=score}});
    if(best>=0){covered.add(best);continue}
    const [a,b,c,d]=box;
    ctx.strokeStyle="#49dcff";ctx.fillStyle="#49dcff";ctx.lineWidth=Math.max(2,w/320);
    ctx.strokeRect(a,b,c-a,d-b);
    ctx.font=Math.max(13,w/62)+"px monospace";
    ctx.fillText("Person",a,Math.max(15,b-5));
  }
  for(const p of posePeople){
    const [a,b,c,d]=p.box;
    ctx.strokeStyle=colors[p.label] || colors[0];ctx.fillStyle=colors[p.label] || colors[0];ctx.lineWidth=Math.max(2,w/320);
    ctx.strokeRect(a,b,c-a,d-b);ctx.fillRect((a+c)/2-2,(b+d)/2-2,5,5);
    ctx.font=Math.max(13,w/62)+"px monospace";
    const id=p.track==null?"ID pending":"#"+p.track;
    const tag=p.label===3?" FALL?":p.label===2?" ZONE":"";
    const fallId=p.fall_track!=null?" / #"+p.fall_track:"";
    ctx.fillText(id+fallId+" "+Math.round(p.score*100)+"%"+tag,a,Math.max(15,b-5));
    for(const [x,y,q] of (p.points || [])){if(q>=.45){ctx.beginPath();ctx.arc(x,y,3,0,2*Math.PI);ctx.fill()}}
  }
  if(s.event>0){
    const label=names[s.event].toUpperCase()+"  /  "+s.score;
    const font=Math.max(12,Math.round(w/56)), pad=Math.round(font*.55);
    const top=s.demo?38:pad;
    ctx.font="bold "+font+"px monospace";
    ctx.fillStyle=s.event===1?"#624715":"#8b2e2e";
    ctx.fillRect(pad,top,ctx.measureText(label).width+2*pad,font+2*pad);
    ctx.fillStyle="#fff";ctx.fillText(label,2*pad,top+pad+font-1);
  }
}
function cells(row,values){for(const value of values){const td=row.insertCell();td.textContent=value}}
async function render(s){
  let img;
  if(s.image){img=new Image();img.src=s.image;await img.decode()}
  if(lastSession!==s.session){dirty=false;drawing=false;first=null;feedback="";lastSession=s.session;$("limit").value=s.config.limit}
  state=s; paint(s,img);
  $("phase").textContent=s.phase;$("device").textContent=s.device||"";$("source").textContent=s.source;
  $("message").textContent=s.error||feedback||s.note||"";
  const ready=s.phase==="Ready", measured=s.people && !["Ready","Opening"].includes(s.phase) && s.fps>0;
  $("start").disabled=!ready||dirty||drawing;$("stop").disabled=!["Ready","Running","Opening"].includes(s.phase);
  $("open").disabled=!["Ended","Error","Stopped"].includes(s.phase);
  for(const id of ["limit","draw","clear","save"])$(id).disabled=!ready;
  $("save").disabled ||= drawing;
  $("hint").textContent=drawing?(first?"Select the opposite corner.":"Select the first corner."):
    dirty?"Unsaved calibration.":s.config.zone?"Restricted rectangle saved.":"Zone disabled. Crowd and fall monitoring are available.";
  $("count").textContent=measured?(s.count ?? s.people.length):"—";$("score").textContent=measured?s.score:"—";
  $("event").textContent=measured?names[s.event]:"—";$("total").textContent=s.total;
  $("clock").textContent=clock(s.seconds) + (measured && !s.demo ? " · "+s.fps+" processing FPS" : "");const body=$("rows");body.replaceChildren();
  for(const a of s.alerts)cells(body.insertRow(),[clock(a.seconds),a.event,a.track??"—",a.count,a.severity+" · "+a.risk]);
  if(!s.alerts.length){const td=body.insertRow().insertCell();td.colSpan=5;td.textContent="No alerts in this session."}
}
async function command(name, data={}){
  try{
    const r=await fetch("/api/"+name,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
    const out=await r.json();if(!r.ok)throw Error(out.error);
    feedback=name==="calibrate"?"Calibration saved.":"";
    return true;
  }catch(e){feedback=e.message;$("message").textContent=feedback;return false}
}
function edit(){if(!dirty)draft=state.config.zone;dirty=true;$("start").disabled=true}
$("limit").oninput=edit;
$("draw").onclick=()=>{edit();drawing=true;first=null;$("save").disabled=true};
$("clear").onclick=()=>{edit();draft=null;drawing=false;first=null};
canvas.onclick=e=>{
  if(!drawing||state.phase!=="Ready")return;
  const r=canvas.getBoundingClientRect(), p=[(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height];
  if(!first){first=p;return}
  draft=[Math.min(first[0],p[0]),Math.min(first[1],p[1]),Math.max(first[0],p[0]),Math.max(first[1],p[1])];
  first=null;drawing=false;
};
$("save").onclick=async()=>{if(await command("calibrate",{zone:dirty?draft:state.config.zone,limit:Number($("limit").value)})){dirty=false}};
for(const id of ["start","stop","open"])$(id).onclick=()=>command(id);
async function poll(){
  try{const r=await fetch("/api/status");if(!r.ok)throw Error();await render(await r.json())}
  catch{ $("phase").textContent="Disconnected";$("message").textContent="Waiting for the local server." }
  setTimeout(poll,180);
}
poll();
