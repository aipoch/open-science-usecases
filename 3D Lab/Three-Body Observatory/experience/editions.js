/* One full-length narrated film per lab. Only ipad.html loads the tablet. */
(() => {
  'use strict';
  const {slug,filename,enter} = document.currentScript.dataset;
  const versioned = /\/experience\/[0-9a-f]{40}\//.test(location.pathname);
  const archive = new URL((versioned ? '../../' : '../')+encodeURIComponent(filename),location.href);
  let session;
  window.downloadLabProject = () => {
    const a = document.createElement('a');
    a.download = filename;
    a.href = archive.href;
    document.body.appendChild(a);
    a.click();
    a.remove();
  };
  async function fetchSession() {
    const list = await fetch(new URL('../../../manifest.json',location.href),{cache:'no-cache'});
    if(!list.ok) throw Error('The project catalog is unavailable.');
    const entry = (await list.json()).find(row => row.name === slug)?.case;
    if (!entry || entry.file_name!==filename || !entry.sha256 || !entry.bytes) throw Error('Project record missing.');
    const key=new URL(archive);
    key.searchParams.set('lab-package-sha256',entry.sha256);
    const cached=await labMedia.get(key.href,entry.bytes,entry.sha256).catch(()=>null);
    if(cached)return cached;
    const res=await fetch(archive,{cache:'no-cache'});
    if(!res.ok)throw Error('The project could not be downloaded.');
    const input=await res.arrayBuffer();
    const digest=await crypto.subtle.digest('SHA-256',input);
    if(input.byteLength!==entry.bytes || Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('')!==entry.sha256)
      throw Error('The project did not match its catalog record. Reload the lab and try again.');
    const file=new File([input],filename,{type:'application/octet-stream'});
    labMedia.put(key.href,file).catch(()=>{});
    return file;
  }
  window.getLabPackage=()=>session || (session=fetchSession().catch(e=>{session=null;throw e;}));
  let interactive=false, started=false, waiting=false, previous, timer, frame, restart=false;
  const tablet=()=>document.querySelector('science-ipad');
  const stage=document.createElement('dialog');
  stage.id='lab-cinema';
  stage.setAttribute('aria-label','Introduction');
  const watches=()=>document.querySelectorAll('[data-lab-watch]');
  function visibility(){
    const pad=tablet();
    if(!pad)return;
    const trigger=document.querySelector('[data-lab-import]');
    const clean=document.body.matches('.clean,.observe,.observing,.focus-mode,.observation,.cinema,.hide-ui') ||
      (!pad.hasAttribute('raised') && trigger && (!trigger.getClientRects().length || getComputedStyle(trigger).visibility==='hidden'));
    pad.hidden=!interactive || stage.open || Boolean(clean);
  }
  function watchLabel(label,state){
    watches().forEach(b=>{b.textContent=label;b.disabled=state==='loading';b.dataset.labWatch=state;});
  }
  function retry(){
    clearTimeout(timer);
    restart=true;
    watchLabel('Retry loading introduction','retry');
  }
  function load(){
    clearTimeout(timer);
    restart=false;
    watchLabel('Loading resources','loading');
    frame=document.createElement('iframe');
    frame.title='Watch introduction';
    frame.allow='autoplay; fullscreen';
    frame.src='./introduction.html?embedded'+(document.querySelector('script[src="tablet.js"]')?'&full':'');
    frame.addEventListener('error',retry,{once:true});
    stage.replaceChildren(frame);
    timer=setTimeout(retry,50000);
  }
  function play(){
    if(restart){waiting=true;load();return;}
    if(!frame?.contentWindow?.labFilm?.ready){waiting=true;return;}
    waiting=false;
    previous=document.activeElement;
    if(tablet()?.hasAttribute('raised'))window.closeLabTablet();
    if(document.pointerLockElement)document.exitPointerLock();
    if(!stage.open)stage.showModal();
    visibility();
    frame.focus({preventScroll:true});
    frame.contentWindow.labFilm.play(0);
  }
  window.playLabFilm=play;
  function leave(){
    if(!stage.open)return;
    frame.contentWindow.labFilm?.pause();
    stage.close();
    if(!started && !interactive)document.querySelector(enter)?.click();
    else previous?.focus?.({preventScroll:true});
    visibility();
  }
  window.addEventListener('message',ev=>{
    if(ev.source!==frame?.contentWindow || ev.origin!==location.origin || ev.data?.slug!==slug)return;
    const type=ev.data.type;
    if(type==='lab-film-ready'){
      clearTimeout(timer);restart=false;
      watchLabel('Watch introduction','ready');
      if(waiting)play();
    }else if(type==='lab-film-error')retry();
    else if(type==='lab-film-ended'||type==='lab-film-skip')leave();
  });
  window.addEventListener('lab-interactive',()=>{started=interactive=true;visibility();});
  window.addEventListener('science-tablet:ready',visibility);
  window.addEventListener('click',ev=>{
    const btn=ev.target.closest?.('button');
    if(!btn)return;
    if(btn.matches(enter)){started=true;waiting=false;return;}
    if(btn.matches('[data-lab-watch]')){
      ev.preventDefault();ev.stopImmediatePropagation();play();
    }else if(btn.id==='openReport' && tablet()){
      ev.preventDefault();ev.stopImmediatePropagation();window.openLabTablet('home');
    }
  },true);
  stage.addEventListener('cancel',e=>{e.preventDefault();leave();});
  function mount(){
    document.body.append(stage);
    const report=document.getElementById('openReport');
    if(report&&tablet()){
      report.title='Open iPad';report.setAttribute('aria-label','Open iPad');
      const caption=report.querySelector('span');
      if(caption)caption.textContent='iPad';
    }
    const observer=new MutationObserver(()=>requestAnimationFrame(visibility));
    for(const el of [document.body,document.documentElement,document.querySelector('[data-lab-import]')?.parentElement]){
      if(el)observer.observe(el,{attributes:true,attributeFilter:['class','hidden','data-clean','data-mode']});
    }
    window.addEventListener('resize',visibility);
    waiting=new URLSearchParams(location.search).get('watch')==='1';
    load();
  }
  document.addEventListener('DOMContentLoaded',mount,{once:true});
})();
