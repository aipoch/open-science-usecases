(() => {
const q=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)], m=JSON.parse(q('#meta').textContent);
const room=q('#room'), cover=q('#cover'), work=q('#workspace'), movie=q('video'), cinema=q('#cinema'), panel=q('aside'), caption=q('#cap'), seek=q('#seek');
let started=false, captions=true, scrubbing=false, resume=false, ready=false, originator, pendingStation=null;
const header=work.querySelector('header');
new ResizeObserver(()=>{work.style.setProperty('--guide-top',(header.offsetHeight+8)+'px')}).observe(header);
function showPanel(on){panel.hidden=!on;q('#inside').setAttribute('aria-expanded',String(on))}
q('#inside').onclick=()=>showPanel(panel.hidden);q('#closeInside').onclick=()=>{showPanel(false);q('#inside').focus()};
function openStation(index){
 showPanel(false);
 if(!ready){pendingStation=index;return}
 const control=room.contentDocument?.querySelectorAll('.nav button')[index];
 if(control){control.click();room.focus()}
}
function tab(i){
 const history=i===1;all('#tabs button').forEach((b,n)=>b.setAttribute('aria-selected',String(n===i)));
 q('#panel').innerHTML=history?
 '<h3>From notebook to proof record</h3><img alt="Recorded notebook execution timeline" src="'+m.trace+'"><p>Claude Fable 5.2 recorded 30 notebook executions. Two errors remain visible in the research record.</p><p>A separate local build of Lean 4.34.1 accepted three public conclusions. The external checkers were not rerun.</p><button data-station="4">Inspect the checker record ↗</button><button data-station="5">Browse the source documents ↗</button>':
 '<h3>When does a plane stay invariant?</h3><p>Rotate a vector in the plane, then switch the operator. A nonzero normal component shows exactly where invariance fails.</p><button data-station="0">Try the vector gimbal ↗</button><h3>The first tower stage</h3><img alt="Measured first-stage operator matrix" src="'+m.figure+'"><p>Separate the three slots, then vary the endpoint amplitude. The finite experiment illustrates one step of the construction.</p><button data-station="1">Inspect the slots ↗</button><button data-station="2">Try the endpoint rail ↗</button>';
 all('[data-station]').forEach(b=>b.onclick=()=>openStation(Number(b.dataset.station)))
}
all('#tabs button').forEach((b,i)=>b.onclick=()=>tab(i));tab(0);
room.onload=()=>{const doc=room.contentDocument,stage=doc?.querySelector('#stage');if(!stage)return;
 const theme=doc.createElement('style');theme.textContent=m.roomTheme;doc.head.append(theme);
 const check=()=>{if(stage.dataset.ready==='true'||doc.querySelector('#hint')?.textContent.startsWith('3D unavailable')){ready=true;labScene.markReady();observer.disconnect();if(pendingStation!==null){const index=pendingStation;pendingStation=null;openStation(index)}}};
 const observer=new MutationObserver(check);observer.observe(stage,{subtree:true,attributes:true,childList:true,characterData:true});check();
 doc.addEventListener('click',e=>{if(e.target.closest('.nav,.pin,#atlas'))showPanel(false)},true)};
async function enter(){
 movie.pause();cinema.hidden=cover.hidden=true;work.hidden=false;work.classList.remove('film-active');
 scrubbing=false;resume=false;
 if(!started){started=true;labScene.begin(() => showPanel(true));if(m.offline)room.srcdoc=await (await labPayload.blob('room')).text();else room.src='room.html'}
 else (originator?.isConnected && originator.closest('#workspace') ? originator : q('#inside')).focus();
}
all('[data-enter]').forEach(b=>b.onclick=enter);
all('[data-watch]').forEach(button=>button.onclick=()=>{
 if(button.dataset.labWatch!=='ready')return;
 originator=button;
 if(labScene.watchCode(enter))return;
 if(!work.hidden)work.classList.add('film-active');
 cover.hidden=true;cinema.hidden=false;movie.muted=false;
 captions=true;q('#cc').setAttribute('aria-pressed','true');
 movie.currentTime=0;sync();q('#play').focus();
 movie.play().catch(sync);
});
function sync(){let t=movie.currentTime,d=movie.duration||m.duration;seek.max=d;if(!scrubbing)seek.value=t;q('#clock').textContent=Math.floor(t)+' / '+Math.round(d)+' s';q('#play').textContent=movie.paused?'Play':'Pause';q('#sound').textContent=movie.muted?'Sound off':'Sound on';const line=captions&&m.cues.find(c=>t>=c.start&&t<c.end);caption.textContent=line?.text||'';caption.hidden=!line}
q('#cc').onclick=e=>{captions=!captions;e.currentTarget.setAttribute('aria-pressed',String(captions));sync()};
q('#sound').onclick=()=>{movie.muted=!movie.muted;sync()};q('#play').onclick=()=>movie.paused?movie.play().catch(sync):movie.pause();
seek.onpointerdown=e=>{resume=!movie.paused;scrubbing=true;movie.pause();seek.setPointerCapture(e.pointerId)};seek.oninput=()=>{movie.currentTime=Number(seek.value);sync()};seek.onlostpointercapture=()=>{scrubbing=false;if(resume&&!movie.ended)movie.play().catch(sync)};
['timeupdate','seeked','seeking','pause','play','loadedmetadata','volumechange'].forEach(ev=>movie.addEventListener(ev,sync));movie.onended=enter;
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!q('#project').open){if(!cinema.hidden)enter();else showPanel(false)}});
})();
