function createLabFilm(finish) {
  const byId = id => document.getElementById(id);
  const screen = byId('film');
  const video = screen.querySelector('video');
  const seek = byId('seek');
  const cues = [
  [
    0.23,
    2.565057,
    "Three stars move under one law of gravity."
  ],
  [
    4.91,
    6.943923,
    "Watch the distance between gold and red."
  ],
  [
    9.32,
    12.643311,
    "Swap their starting vertical speeds, and the paths change."
  ],
  [
    14.32,
    18.252426,
    "At the same time, the original gap is over seven times as wide."
  ]
];
  const notes = [...screen.querySelectorAll('.filmNote')];
  const times = [[2.65, 6.8], [8.8, 13.5], [14.0, 18.6]];
  let captions = true;
  let dragging = false;
  let resume = false;
  function sync() {
    const time = video.currentTime;
    const duration = video.duration || 20;
    const cue = cues.find(([start, end]) => time >= start && time < end);
    byId('subtitles').textContent = captions && cue ? cue[2] : '';
    byId('elapsed').textContent = '0:' + String(Math.floor(time)).padStart(2, '0') + ' / 0:' + Math.round(duration);
    seek.max = duration;
    if (!dragging) seek.value = time;
    byId('togglePlay').textContent = video.paused ? 'Play' : 'Pause';
    byId('mute').textContent = video.muted ? 'Unmute' : 'Mute';
    notes.forEach((note, i) => note.hidden = time < times[i][0] || time >= times[i][1]);
  }
  const play = () => video.play().catch(sync);
  let frame;
  function removeCode() {
    frame?.remove();
    frame = null;
    screen.classList.remove('playing-code');
  }
  function playRecording() {
    video.currentTime = 0;
    sync();
    byId('togglePlay').focus({preventScroll:true});
    play();
  }
  window.addEventListener('message', async event => {
    if (!frame || event.source !== frame.contentWindow) return;
    if (location.protocol !== 'file:' && event.origin !== location.origin) return;
    if (event.data?.type === 'open-science:introduction-ended') close();
    if (event.data?.type !== 'open-science:introduction-error') return;
    removeCode();
    try {
      await labScene.prepareRecording(video);
      if (!screen.hidden) playRecording();
    } catch {
      close();
    }
  });
  function close() {
    if (screen.hidden) return;
    removeCode();
    dragging = resume = false;
    video.pause();
    screen.hidden = true;
    finish();
  }
  byId('skip').onclick = close;
  video.onended = close;
  byId('togglePlay').onclick = () => video.paused ? play() : video.pause();
  byId('mute').onclick = () => {video.muted = !video.muted; sync();};
  byId('cc').onclick = () => {
    captions = !captions;
    byId('cc').setAttribute('aria-pressed', String(captions));
    sync();
  };
  seek.onpointerdown = event => {
    dragging = true;
    resume = !video.paused;
    video.pause();
    seek.setPointerCapture(event.pointerId);
  };
  seek.oninput = () => { video.currentTime = Number(seek.value); sync(); };
  seek.onlostpointercapture = () => {
    dragging = false;
    if (resume && !screen.hidden && !video.ended) play();
    resume = false;
  };
  for (const type of ['play','pause','loadedmetadata','seeked','seeking','volumechange','timeupdate']) {
    video.addEventListener(type, sync);
  }
  return {
    video, close,
    show() {
      screen.hidden = false;
      if (!labScene.codeDocument) return playRecording();
      frame = document.createElement('iframe');
      frame.allow = 'autoplay';
      frame.title = 'Three-Body Observatory introduction';
      frame.srcdoc = labScene.codeDocument;
      screen.classList.add('playing-code');
      screen.prepend(frame);
      byId('skip').focus({preventScroll:true});
    }
  };
}
