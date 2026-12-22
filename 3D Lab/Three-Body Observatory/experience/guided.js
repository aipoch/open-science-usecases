(() => {
  const $ = id => document.getElementById(id);
  const scene = $('interface');
  const body = document.body;
  const local = $('localProject');
  const importer = document.querySelector('[data-lab-import]');
  const panel = $('inside');
  const toggle = $('insideToggle');
  const embedded = window.parent !== window;
  const host = embedded && document.referrer ? new URL(document.referrer).origin : location.origin;
  let entered = false;
  let project = false;
  let resumeFilm = false;
  let entryAction;
  let previousFocus;
  let restoreGuide = false;

  function send(type) {
    if (!local && host !== 'null') window.parent.postMessage({type}, host);
  }
  function updateAccess() {
    const showingFilm = !$('film').hidden;
    const blocked = project || showingFilm || !$('lab-construction').hidden;
    scene.inert = blocked || !entered || body.classList.contains('clean');
    $('home').inert = $('topActions').inert = panel.inert = blocked;
    $('view').inert = blocked || !entered;
    window.dispatchEvent(new CustomEvent('observatory-pause', {detail: blocked || !entered}));
  }
  // Observation and the camera tour hide the guide temporarily. Keep the
  // user's choice independent of effective visibility, including on Escape.
  let requestedGuide = false;
  let observing = body.classList.contains('clean');
  let guideScroll = 0;
  function drawGuide() {
    const visible = requestedGuide && !observing;
    panel.hidden = !visible;
    toggle.setAttribute('aria-expanded', String(visible));
    body.classList.toggle('with-guide', visible);
  }
  function setGuide(open) {
    requestedGuide = open;
    drawGuide();
    window.dispatchEvent(new Event('resize'));
  }
  function alignGuide() {
    const rect = $('topActions').getBoundingClientRect();
    if (!rect.width) return;
    body.style.setProperty('--panel-top', (rect.bottom + 12) + 'px');
    body.style.setProperty('--view-edge', Math.max(0, rect.left - 12) + 'px');
    if (entered && !panel.hidden) window.dispatchEvent(new Event('resize'));
  }
  // Align related elements after the current ResizeObserver delivery.
  // The guide and its adjacent controls can change size in the same frame.
  let layoutFrame;
  function requestLayout() {
    if (layoutFrame) return;
    layoutFrame = requestAnimationFrame(() => {
      layoutFrame = 0;
      placeGuideAboveDock();
      alignGuide();
    });
  }
  const frameSize = new ResizeObserver(requestLayout);
  frameSize.observe($('topActions'));
  const tabs = [...$('researchTabs').querySelectorAll('button')];
  function selectTab(index) {
    tabs.forEach((button, i) => {
      $(button.getAttribute('aria-controls')).hidden = i !== index;
      button.setAttribute('aria-selected', String(i === index));
      button.tabIndex = i === index ? 0 : -1;
    });
    panel.scrollTop = 0;
  }
  tabs.forEach((button, index) => {
    button.onclick = () => selectTab(index);
    button.onkeydown = event => {
      if (['ArrowRight','ArrowLeft'].includes(event.key)) {
        event.preventDefault();
        selectTab(1-index);
        tabs[1-index].focus();
      }
    };
  });
  $('researchTabs').addEventListener('keydown', event => event.stopPropagation());
  selectTab(0);
  toggle.onclick = () => setGuide(panel.hidden);
  $('insideClose').onclick = () => { setGuide(false); toggle.focus(); };
  function enter(action) {
    if (entered) {
      setGuide(restoreGuide && !action);
      restoreGuide = false;
      updateAccess();
      previousFocus?.focus({preventScroll:true});
      previousFocus = null;
      action?.();
      return;
    }
    entered = true;
    $('home').hidden = true;
    body.classList.remove('cover');
    entryAction = action;
    setGuide(false);
    labScene.begin();
    updateAccess();
  }
  const construction = new MutationObserver(() => {
    if (!$('lab-construction').hidden) return;
    construction.disconnect();
    importer.disabled = toggle.disabled = false;
    setGuide(!entryAction && innerWidth >= 1120 && innerHeight >= 640);
    updateAccess();
    $('deep').focus({preventScroll:true});
    entryAction?.();
    entryAction = null;
  });
  construction.observe($('lab-construction'), {attributes:true,attributeFilter:['hidden']});
  $('enter').onclick = () => enter();
  function visit(action) {
    setGuide(false);
    if (entered) action(); else enter(action);
  }
  for (const button of panel.querySelectorAll('[data-section]')) {
    button.onclick = () => visit(() => window.openChapter(button.dataset.section));
  }
  for (const button of panel.querySelectorAll('[data-go]')) {
    button.onclick = () => visit(() => {
      document.querySelector('[data-code="' + button.dataset.go + '"]').click();
      $('finish').click();
      if ($('dist').getAttribute('aria-pressed') !== 'true') $('dist').click();
    });
  }
  new MutationObserver(() => {
    const clean = body.classList.contains('clean');
    if (clean === observing) return;
    if (clean && requestedGuide) guideScroll = panel.scrollTop;
    observing = clean;
    drawGuide();
    if (!clean) {
      alignGuide();
      if (requestedGuide) panel.scrollTop = guideScroll;
    }
    if (entered) window.dispatchEvent(new Event('resize'));
  }).observe(body, {attributes:true, attributeFilter:['class']});
  const dock = $('dock');
  function placeGuideAboveDock() {
    const bounds = dock.getBoundingClientRect();
    if (bounds.height) body.style.setProperty('--dock-clearance',
      Math.ceil(innerHeight - bounds.top + 12) + 'px');
  }
  frameSize.observe(dock);
  window.addEventListener('resize', placeGuideAboveDock);
  $('focusOff').setAttribute('aria-label','Stop tracking');
  $('focusOff').title = 'Stop tracking';
  const film = createLabFilm(() => enter());
  for (const button of document.querySelectorAll('[data-lab-watch]')) {
    button.onclick = () => {
      if (button.dataset.labWatch !== 'ready') return;
      previousFocus = button;
      restoreGuide = !panel.hidden;
      film.show();
      updateAccess();
    };
  }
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
    if (event.data?.type === 'open-science:lab-ping' && window.ready) send('open-science:lab-ready');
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
  window.addEventListener('keydown', event => {
    if (project || document.querySelector('dialog[open]')) return;
    // Keep the H shortcut available even when the tab strip owns focus.
    if (entered && event.key.toLowerCase() === 'h' && $('film').hidden &&
        $('lab-construction').hidden && !event.altKey && !event.ctrlKey && !event.metaKey) {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (!event.repeat) $(observing ? 'wake' : 'hide').click();
      return;
    }
    if (observing) return;
    if (event.key === 'Escape') {
      if (!$('film').hidden) {film.close(); event.stopPropagation(); return;}
      if (!panel.hidden) {setGuide(false);toggle.focus();event.stopPropagation();return;}
    }
    if (event.target.closest('#inside, #topActions, #film, #home, #replay') &&
        !event.target.closest('[role="tab"]')) event.stopPropagation();
  },true);
  // The native renderer has built the first frame before setting this flag.
  function ready() {
    if (window.fail) {
      $('home').hidden = true;
      $('lab-construction').hidden = true;
      body.classList.remove('cover');
      return;
    }
    if (!window.ready) {requestAnimationFrame(ready);return;}
    labScene.markReady();
    if (!entered && location.hash === '#explore') enter();
    updateAccess();
    send('open-science:lab-ready');
  }
  ready();
})();
