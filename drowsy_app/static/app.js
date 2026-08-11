const $ = (id) => document.getElementById(id);
let alarmTimer = null;

function toast(message) {
  $('toast').textContent = message;
  $('toast').classList.remove('hidden');
  setTimeout(() => $('toast').classList.add('hidden'), 3000);
}

function startAlarm() {
  if (!$('soundToggle').checked || alarmTimer) return;
  const alertAudio = $('alertAudio');
  alertAudio.volume = 1;
  alertAudio.currentTime = 0;
  const playback = alertAudio.play();
  if (playback) playback.catch(() => {
    $('soundStatus').textContent = 'Browser blocked audio; macOS alarm is active';
  });
  // Keep a marker so repeated status polling does not restart the recording.
  alarmTimer = 'audio-playing';
}

function stopAlarm() {
  if (typeof alarmTimer === 'number') clearInterval(alarmTimer);
  alarmTimer = null;
  const alertAudio = $('alertAudio');
  alertAudio.pause();
  alertAudio.currentTime = 0;
}

async function action(name) {
  if (name === 'start') {
    const alertAudio = $('alertAudio');
    alertAudio.muted = true;
    await alertAudio.play().catch(() => {});
    alertAudio.pause();
    alertAudio.currentTime = 0;
    alertAudio.muted = false;
    $('soundStatus').textContent = 'Custom alert ready — alarm on danger';
  }
  const response = await fetch(`/api/monitoring/${name}`, { method: 'POST' });
  const result = await response.json();
  toast(result.message);
  if (result.success && name === 'start') {
    $('feed').src = `/video-feed?t=${Date.now()}`;
    $('feed').classList.remove('hidden'); $('placeholder').classList.add('hidden');
  }
  if (name === 'stop') {
    stopAlarm();
    $('feed').src = ''; $('feed').classList.add('hidden'); $('placeholder').classList.remove('hidden');
  }
}

function renderStatus(s) {
  $('state').textContent = s.state; $('message').textContent = s.message;
  $('score').textContent = Math.round(s.score || 0); $('ear').textContent = Number(s.ear || 0).toFixed(3);
  $('mar').textContent = Number(s.mar || 0).toFixed(3); $('closed').textContent = `${s.eye_closed_seconds || 0}s`;
  $('yawns').textContent = s.yawn_count || 0; $('headYaw').textContent = `${s.head_yaw || 0}°`; $('fps').textContent = `${s.fps || 0} FPS`;
  $('livePill').textContent = s.running ? 'LIVE' : 'OFFLINE';
  $('livePill').className = `rounded-full px-3 py-1 text-xs font-bold ${s.running ? 'bg-emerald-400/20 text-emerald-300' : 'bg-slate-700'}`;
  const danger = s.severity === 'danger', warning = s.severity === 'warning';
  $('state').className = `mt-2 break-words text-2xl font-black sm:text-4xl ${danger ? 'text-rose-400' : warning ? 'text-amber-300' : 'text-emerald-300'}`;
  $('score').className = `grid h-14 w-14 shrink-0 place-content-center rounded-full border-4 text-base font-black sm:h-16 sm:w-16 sm:text-lg ${danger ? 'border-rose-500 text-rose-400' : warning ? 'border-amber-400 text-amber-300' : 'border-emerald-400 text-emerald-300'}`;
  if (['DROWSY', 'EYE_OBSTRUCTION', 'INDEX_FINGER_ALERT'].includes(s.state)) startAlarm(); else stopAlarm();
}

async function refresh() {
  try { renderStatus(await (await fetch('/api/status')).json()); } catch (_) {}
}

async function refreshEvents() {
  try {
    const events = await (await fetch('/api/events?limit=8')).json();
    $('events').innerHTML = events.length ? events.map(e => `<div class="flex min-w-0 flex-col gap-1 rounded-lg bg-ink/60 px-3 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:px-4"><div class="min-w-0"><span class="block break-words font-bold ${e.severity === 'danger' ? 'text-rose-400' : 'text-amber-300'} sm:inline">${e.event_type}</span><span class="block break-words text-slate-400 sm:ml-3 sm:inline">${e.message}</span></div><time class="shrink-0 text-xs text-slate-500">${new Date(e.created_at).toLocaleString()}</time></div>`).join('') : '<p class="text-slate-500">No events recorded.</p>';
  } catch (_) {}
}

$('startBtn').addEventListener('click', () => action('start'));
$('stopBtn').addEventListener('click', () => action('stop'));
$('soundToggle').addEventListener('change', () => {
  if (!$('soundToggle').checked) stopAlarm();
});
$('testSoundBtn').addEventListener('click', async () => {
  $('soundToggle').checked = true;
  stopAlarm();
  const alertAudio = $('alertAudio');
  alertAudio.volume = 1;
  let nativeResult = null;
  try {
    nativeResult = await (await fetch('/api/alert/test', { method: 'POST' })).json();
  } catch (_) {
    nativeResult = { success: false, message: 'Could not contact the server' };
  }
  try {
    await alertAudio.play();
    $('soundStatus').textContent = nativeResult.success ? 'Browser + macOS audio active' : 'Browser audio active';
    toast(nativeResult.message);
    setTimeout(() => {
      alertAudio.pause();
      alertAudio.currentTime = 0;
    }, 4000);
  } catch (_) {
    $('soundStatus').textContent = nativeResult.success ? 'macOS audio active' : 'Audio playback failed';
    toast(nativeResult.success ? nativeResult.message : 'Check macOS Sound output and volume.');
  }
});
setInterval(refresh, 500); setInterval(refreshEvents, 3000); refresh(); refreshEvents();
