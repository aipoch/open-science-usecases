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
      const open = indexedDB.open('three-body-observatory-media', 1);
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
  let retryTimer

  function revealScene() {
    if (!entered || !ready || !displayed) return
    requestAnimationFrame(() => requestAnimationFrame(() => {
      document.getElementById('lab-construction').hidden = true
      window.dispatchEvent(new Event('lab-interactive'))
      clearTimeout(retryTimer)
    }))
  }

  function begin() {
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

  async function hostedIntroduction(media) {
    const source = new URL(media.dataset.src, location.href)
    const checksum = media.dataset.sha256
    const expectedSize = Number(media.dataset.bytes)
    const key = new URL('/__lab-media/' + checksum, location.origin)
    const cached = await labMedia.get(key.href, expectedSize, checksum).catch(() => null)
    if (cached) return cached
    const response = await fetch(source, { credentials: 'omit' })
    if (response.status !== 200) throw new Error('Introduction download failed')
    const recording = await response.blob()
    if (!await verified(recording, expectedSize, checksum)) throw new Error('Introduction integrity check failed')
    await labMedia.put(key.href, recording).catch(() => undefined)
    return recording
  }

  let codeDocument

  async function prepareRecording(video) {
    codeDocument = undefined
    const recording = video.dataset.payload
      ? await window.labPayload.blob(video.dataset.payload)
      : await hostedIntroduction(video)
    video.src = URL.createObjectURL(recording)
  }

  async function prepareIntroduction(video, buttons) {
    // The optional code film and the fallback have independent integrity checks.
    const film = document.getElementById('film')
    try {
      const code = video.dataset.payload
        ? await window.labPayload.blob('code')
        : await hostedIntroduction(film)
      codeDocument = await code.text()
    } catch {
      await prepareRecording(video)
    }
    for (const button of buttons) {
      button.disabled = false
      button.dataset.labWatch = 'ready'
      button.textContent = 'Watch introduction'
    }
  }

  function loadIntroduction() {
    const video = document.querySelector('video[data-payload], video[data-src]')
    const buttons = [...document.querySelectorAll('[data-lab-watch]')]
    const load = () => {
      for (const button of buttons) {
        button.textContent = 'Loading resources'
        button.disabled = true
      }
      prepareIntroduction(video, buttons).catch(() => {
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
    const reload = document.querySelector('#lab-construction button')
    if (reload) reload.onclick = () => location.reload()

    const actions = document.querySelector('[data-lab-import]')?.parentElement
    if (!actions) return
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
    const resize = new ResizeObserver(() => requestAnimationFrame(alignPanel))
    resize.observe(actions)
    resize.observe(panel)
    window.addEventListener('resize', alignPanel)
    alignPanel()
  })

  return { begin, markReady, get codeDocument() { return codeDocument }, prepareRecording }
})()
