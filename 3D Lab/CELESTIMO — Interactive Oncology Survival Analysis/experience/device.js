(() => {
  const $=id=>document.getElementById(id), body=document.body;
  const panel=$('inside'), toggle=$('insideToggle'), importer=document.querySelector('[data-lab-import]');
  const local=$('localProject'), embedded=parent!==window;
  const host=embedded&&document.referrer?new URL(document.referrer).origin:location.origin;
  const media=$('film').querySelector('video');
  let entered=false, project=false, previousFocus=null, resumeFilm=false, started=false;
  const film=createLabFilm(enter);
  // The study report inside the iPad uses exactly the verified introduction.
  window.studyMedia=()=>media.src;
  function send(type){
    if(!local && host!=='null') parent.postMessage({type},host);
  }
  function updateAccess(){
    const presenting=!$('film').hidden || !$('lab-construction').hidden;
    const blocked=project||presenting||!entered;
    body.toggleAttribute('data-blocked',blocked);
    body.classList.toggle('presenting',presenting);
    $('world').inert=$('workspace').inert=blocked;
    $('front').inert=presenting||project;
    $('film').inert=project;
    const tablet=document.querySelector('science-ipad');
    if(tablet) tablet.inert=blocked;
    if(blocked) window.studioScene?.resetKeys();
  }
  function showGuide(show,refresh=true){
    panel.hidden=!show;
    toggle.setAttribute('aria-expanded',String(show));
    if(show) {
      const bounds=$('topActions').getBoundingClientRect();
      panel.style.left=bounds.left+'px';panel.style.width=bounds.width+'px';
      if(innerWidth<1041){$('nav').classList.remove('open');$('menu').setAttribute('aria-expanded','false')}
    }
    if(refresh) window.studioScene?.refresh();
  }
  const tabs=[$('expTab'),$('trailTab')];
  function tab(which){
    tabs.forEach((b,i)=>{
      b.setAttribute('aria-selected',String(i===which));
      b.tabIndex=i===which?0:-1;
      $(b.getAttribute('aria-controls')).hidden=i!==which;
    });
    $('contents').scrollTop=0;
  }
  tabs.forEach((b,i)=>{
    b.onclick=()=>tab(i);
    b.onkeydown=e=>{
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
      e.preventDefault();e.stopPropagation();
      const n=e.key==='Home'?0:e.key==='End'?1:1-i;tab(n);tabs[n].focus();
    }
  });
  window.focusStation=()=>{tab(0);showGuide(true,false)};
  $('revisit').onclick=()=>window.studioScene?.revisit();
  $('insideClose').onclick=()=>{showGuide(false);toggle.focus({preventScroll:true})};
  toggle.onclick=()=>showGuide(panel.hidden);
  $('menu').onclick=()=>{if(!panel.hidden&&innerWidth<=700)showGuide(false)};
  function observe(){
    body.classList.toggle('clean');
    window.studioScene?.resetKeys();window.studioScene?.refresh();
    if(body.classList.contains('clean'))$('wake').focus({preventScroll:true});else $('observe').focus({preventScroll:true});
  }
  $('wake').onclick=$('observe').onclick=observe;
  function enter(){
    if(entered){updateAccess();previousFocus?.focus({preventScroll:true});previousFocus=null;return}
    entered=true;
    $('front').hidden=true;
    body.classList.remove('cover');
    showGuide(innerWidth>=1024 && innerHeight>=610);
    if(!body.classList.contains('no-gl'))labScene.begin();
    updateAccess();
  }
  $('enter').onclick=enter;
  new MutationObserver(()=>{
    if(!$('lab-construction').hidden)return;
    updateAccess();
    $('view').focus({preventScroll:true});
  }).observe($('lab-construction'),{attributes:true,attributeFilter:['hidden']});
  for(const button of document.querySelectorAll('[data-lab-watch]')){
    button.onclick=()=>{
      if(button.dataset.labWatch!=='ready')return;
      previousFocus=button;
      film.show();
      updateAccess();
    };
  }
  function ready(){
    if(started||!document.documentElement.hasAttribute('data-lab-ready'))return;
    started=true;labScene.markReady();
    if(location.hash==='#explore')enter();
    if(entered)window.studioScene?.refresh();
    updateAccess();send('open-science:lab-ready');
  }
  window.addEventListener('open-science:lab-ready',ready);
  window.addEventListener('studio-unavailable',()=>{$('lab-construction').hidden=true;updateAccess()});
  ready();updateAccess();
  window.addEventListener('keydown',event=>{
    if(project||body.classList.contains('tablet-raised')||body.classList.contains('help-open'))return;
    if(!$('film').hidden){
      if(event.key==='Escape'){event.stopPropagation();film.close()}
      if(event.code==='Space'&&!event.target.matches('button,input')){event.preventDefault();$('togglePlay').click()}
      if(event.key==='Tab'){
        if(event.shiftKey&&event.target===$('skip')){event.preventDefault();$('cc').focus()}
        else if(!event.shiftKey&&event.target===$('cc')){event.preventDefault();$('skip').focus()}
      }
    }else if(entered&&event.key==='Escape'&&!panel.hidden&&!body.classList.contains('clean')&&!$('nav').classList.contains('open')){
      event.stopPropagation();$('insideClose').click();
    }
  },true);

  function projectState(open) {
    if (project === open) return;
    project = open;
    if (open) {
      resumeFilm = !film.video.paused;
      film.video.pause();
    } else {
      if (resumeFilm && !$('film').hidden) film.video.play().catch(() => {});
      resumeFilm = false;
    }
    updateAccess();
    if (!open && $('film').hidden) importer.focus({preventScroll:true});
  }
  window.addEventListener('message', event => {
    if (event.source !== parent || event.origin !== host) return;
    if (event.data?.type === 'open-science:lab-ping' && started) send('open-science:lab-ready');
    if (event.data?.type === 'open-science:project-visibility') projectState(!!event.data.open);
  });
  importer.onclick = () => {
    if (!local) {send('open-science:project');return;}
    projectState(true);
    local.showModal();
    $('agentToggle').setAttribute('aria-expanded','true');
    $('instructions').hidden = false;
  };
  if (local) {
    local.onclose = () => projectState(false);
    $('dismissProject').onclick = () => local.close();
    $('agentToggle').onclick = () => {
      $('instructions').hidden = !$('instructions').hidden;
      $('agentToggle').setAttribute('aria-expanded',String(!$('instructions').hidden));
    };
    $('copyLocal').onclick = async () => {
      try {
        await navigator.clipboard.writeText($('instructions').value);
        $('copyText').textContent = 'Copied';
        setTimeout(() => $('copyText').textContent = 'Copy', 1700);
      } catch {
        $('instructions').hidden = false;
        $('agentToggle').setAttribute('aria-expanded','true');
        $('instructions').focus();
        $('instructions').select();
      }
    };
    $('saveLocal').onclick = async () => {
      const button = $('saveLocal');
      button.disabled = true;
      button.textContent = 'Verifying…';
      try {
        const blob = await labPayload.blob('archive');
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = button.dataset.file;
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 60000);
        button.textContent = 'Save to device';
      } catch {button.textContent = 'Try again';}
      finally {button.disabled = false;}
    };
  }
})();
