// Direct HTTP entry only. Keep each verified resource across ordinary reloads.
// WebKit can lose CacheStorage response bodies when a document is replaced.
const labMedia = (() => {
  const table = 'assets';
  function transact(write, request) {
    return new Promise((resolve, reject) => {
      let db, expired = false;
      const timeout = setTimeout(() => {
        expired = true;
        db?.close();
        reject(new Error('Persistent storage timed out'));
      }, 6000);
      const done = (value, failure) => {
        clearTimeout(timeout);
        db?.close();
        if (failure) reject(failure); else resolve(value);
      };
      const open = indexedDB.open('celestimo-studio-media', 1);
      open.onupgradeneeded = () => open.result.createObjectStore(table);
      open.onerror = () => done(null, open.error);
      open.onsuccess = () => {
        db = open.result;
        if (expired) { db.close(); return; }
        try {
          const tx = db.transaction(table, write ? 'readwrite' : 'readonly');
          const result = request(tx.objectStore(table));
          tx.oncomplete = () => done(result.result);
          tx.onabort = () => done(null, tx.error || new Error('Storage unavailable'));
        } catch (error) { done(null, error); }
      };
    });
  }
  // Prefer the release Cache Storage format. WebKit's transient cache can
  // report a successful write but discard the body at the next navigation.
  async function responseCache(key) {
    const film = key.includes('/__lab-media/');
    if (/AppleWebKit/.test(navigator.userAgent) && !/Chrom(e|ium)\//.test(navigator.userAgent)) return null;
    try {
      return await caches.open(film ? 'open-science-introductions-v1' : 'open-science-lab-packages-v1');
    } catch { return null; }
  }
  async function get(key, size, hash) {
    const cache = await responseCache(key);
    const response = await cache?.match(key).catch(() => null);
    const data = response
      ? {buffer: await response.arrayBuffer(), type: response.headers.get('content-type') || ''}
      : await transact(false, store => store.get(key));
    if (!data) return;
    if (data.buffer?.byteLength === size && crypto.subtle) {
      const digest = await crypto.subtle.digest('SHA-256', data.buffer);
      const value = Array.from(new Uint8Array(digest), v => v.toString(16).padStart(2, '0')).join('');
      if (value === hash) return new Blob([data.buffer], { type:data.type });
    }
    if (response) await cache.delete(key);
    else await transact(true, store => store.delete(key));
  }
  async function put(key, file) {
    const cache = await responseCache(key);
    if (cache) {
      try {
        await cache.put(key, new Response(file));
        return;
      } catch {}
    }
    const record = {type:file.type, buffer:await file.arrayBuffer()};
    await transact(true, store => store.put(record, key));
  }
  return {get,put};
})();

/* Shared lifecycle for the independently published scene entries. */
const labScene = (() => {
  let entered = false
  let ready = false
  let displayed = false
  let openGuide
  let codeAvailable = false
  let retryTimer

  function revealScene() {
    if (!entered || !ready || !displayed) return
    requestAnimationFrame(() => requestAnimationFrame(() => {
      document.getElementById('lab-construction').hidden = true
      window.dispatchEvent(new Event('lab-interactive'))
      if (!openGuide) return
      clearTimeout(retryTimer)
      for (const button of document.querySelectorAll('[data-lab-actions] > button')) button.disabled = false
      openGuide()
      openGuide = undefined
    }))
  }

  function begin(showGuide) {
    if (entered) return
    openGuide = showGuide
    entered = true
    const screen = document.getElementById('lab-construction')
    screen.hidden = false
    displayed = false
    screen.querySelector('button').hidden = true
    // Show one assembly cycle on entry, then dismiss as soon as the renderer is ready.
    const animation = getComputedStyle(screen.querySelector('.lab-bench'))
    const duration = parseFloat(animation.animationDuration) * 1000 || 0
    setTimeout(() => { displayed = true; revealScene() }, duration)
    clearTimeout(retryTimer)
    retryTimer = setTimeout(() => { screen.querySelector('button').hidden = false }, 20000)
    revealScene()
  }

  function markReady() {
    ready = true
    revealScene()
  }

  async function verified(recording, size, checksum) {
    if (!recording || recording.size !== size) return false
    if (!globalThis.crypto?.subtle) throw new Error('SHA-256 requires HTTPS or localhost')
    const digest = await crypto.subtle.digest('SHA-256', await recording.arrayBuffer())
    return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('') === checksum
  }

  async function hostedIntroduction(video) {
    const source = new URL(video.dataset.src, location.href)
    const checksum = video.dataset.sha256
    const expectedSize = Number(video.dataset.bytes)
    const key = new URL('/__lab-media/' + checksum, location.origin)
    let cache
    try { cache = await window.caches?.open('open-science-introductions-v1') } catch {}
    const saved = await cache?.match(key).catch(() => undefined)
    const cached = await saved?.blob().catch(() => undefined)
    if (cached && await verified(cached, expectedSize, checksum)) return cached
    if (saved) await cache?.delete(key).catch(() => false)
    const response = await fetch(source, { credentials: 'omit' })
    if (response.status !== 200) throw new Error('Introduction download failed')
    const recording = await response.blob()
    if (!await verified(recording, expectedSize, checksum)) throw new Error('Introduction integrity check failed')
    await cache?.put(key, new Response(recording)).catch(() => undefined)
    return recording
  }

  async function prepareIntroduction(video) {
    const recording = video.dataset.payload
      ? await window.labPayload.blob(video.dataset.payload)
      : await hostedIntroduction(video)
    video.src = URL.createObjectURL(recording)
  }

  function enableWatch(buttons) {
    for (const button of buttons) {
      button.disabled = false
      button.dataset.labWatch = 'ready'
      button.textContent = 'Watch introduction'
    }
  }

  function loadIntroduction() {
    const video = document.querySelector('video[data-payload], video[data-src]')
    const buttons = [...document.querySelectorAll('[data-lab-watch]')]
    const load = async () => {
      for (const button of buttons) {
        button.textContent = 'Loading resources'
        button.disabled = true
      }
      if (!video.dataset.payload) {
        const response = await fetch('introduction.html', { method: 'HEAD' }).catch(() => null)
        codeAvailable = Boolean(response?.ok && response.headers.get('Content-Type')?.includes('text/html'))
      }
      if (codeAvailable) return enableWatch(buttons)
      prepareIntroduction(video).then(() => enableWatch(buttons)).catch(() => {
        for (const button of buttons) {
          button.textContent = 'Retry loading introduction'
          button.disabled = false
          button.addEventListener('click', retry, { capture: true })
        }
      })
    }
    function retry(event) {
      event.stopImmediatePropagation()
      for (const button of buttons) button.removeEventListener('click', retry, true)
      load()
    }
    load()
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelector('#lab-construction button').onclick = () => location.reload()

    const actions = document.querySelector('[data-lab-import]').parentElement
    const panel = document.querySelector('[data-lab-inside]')
    actions.setAttribute('data-lab-actions', '')
    function alignPanel() {
      if (!panel.getClientRects().length) return
      const bounds = actions.getBoundingClientRect()
      if (!bounds.width) return
      const parent = panel.offsetParent
      const origin = parent ? parent.getBoundingClientRect().left + parent.clientLeft : 0
      panel.style.left = (bounds.left - origin) + 'px'
      panel.style.width = bounds.width + 'px'
      panel.style.right = 'auto'
      panel.style.boxSizing = 'border-box'
    }
    const resize = new ResizeObserver(alignPanel)
    resize.observe(actions)
    resize.observe(panel)
    window.addEventListener('resize', alignPanel)
    alignPanel()
  })

  function watchCode(enter) {
    if (!codeAvailable) return false
    const dialog = document.createElement('dialog')
    dialog.className = 'lab-introduction'
    dialog.setAttribute('aria-label', 'Laboratory introduction')
    const frame = document.createElement('iframe')
    frame.title = 'Laboratory introduction'
    frame.allow = 'autoplay; fullscreen'
    frame.src = 'introduction.html'
    const skip = document.createElement('button')
    skip.textContent = 'Enter scene ↗'
    function finish() {
      window.removeEventListener('message', onMessage)
      dialog.close()
      dialog.remove()
      enter()
    }
    function onMessage(event) {
      if (event.source === frame.contentWindow && event.origin === location.origin &&
          event.data?.type === 'open-science:introduction-ended') finish()
    }
    skip.onclick = finish
    dialog.oncancel = event => { event.preventDefault(); finish() }
    window.addEventListener('message', onMessage)
    dialog.append(frame, skip)
    document.body.append(dialog)
    dialog.showModal()
    skip.focus()
    return true
  }

  return { begin, markReady, watchCode }
})()
