'use strict';
document.documentElement.setAttribute('dir', 'rtl');
document.documentElement.setAttribute('lang', 'fa');

/* ============ ثابت‌ها ============ */
const LETTERS = [
  { k: 'R', n: 'واقع‌گرا', l: ['واقع‌گرا', 'عملی و فنی'] },
  { k: 'I', n: 'پژوهشی', l: ['پژوهشی', 'تحلیلی و علمی'] },
  { k: 'A', n: 'هنری', l: ['هنری', 'خلاق و طراح'] },
  { k: 'S', n: 'اجتماعی', l: ['اجتماعی', 'یاری‌گر و مربی'] },
  { k: 'E', n: 'متهور', l: ['متهور', 'رهبر و مدیر'] },
  { k: 'C', n: 'قراردادی', l: ['قراردادی', 'منظم و دقیق'] }
];
const METRICS = [
  ['income', 'درآمد'], ['unemployment', 'نرخ بیکاری'], ['demand', 'تقاضای بازار'],
  ['job_security', 'امنیت شغلی'], ['difficulty', 'سختی تحصیل'], ['duration', 'مدت تحصیل'],
  ['migration', 'پتانسیل مهاجرت']
];
const LABEL = Object.fromEntries([['interest', 'رغبت'], ['subject', 'هم‌خوانی درسی'], ...METRICS]);
const CONF = { high: ['safe', 'اطمینان بالا'], medium: ['target', 'اطمینان متوسط'], low: ['dream', 'اطمینان کم'] };
const MARKETS = [['iran', 'بازار ایران'], ['abroad', 'بازار خارج']];
const KEY = 'rahyab-v3';

/* ============ ابزارها ============ */
const $ = s => document.querySelector(s);
const fa = n => Number(n).toLocaleString('fa-IR');
const en = s => String(s).replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d)).replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/[٬,\s]/g, '');
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = v => Number.isInteger(v) ? fa(v) : fa(Math.round(v * 100) / 100);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* هیچ‌چیز جز همین درخواست‌ها به سرور نمی‌رود و فقط مرورگر خود کاربر چیزی نگه می‌دارد. */
async function api(path, body) {
  const options = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  const r = await fetch(path, options);
  if (!r.ok) {
    let message = r.statusText;
    try { const j = await r.json(); message = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail); } catch (e) { /* keep statusText */ }
    throw new Error(message);
  }
  return r.json();
}

/* ============ حالت برنامه ============ */
const S = {
  step: 0, qi: 0, status: null, test: null, quiz: null, choices: {}, subjects: {}, profile: null,
  weights: null, challenge: null, market: 'iran', rank: '',
  majors: [], results: null, error: '', noRank: false, filter: 'all', compare: [], timer: null,
  videoBlob: null, videoUrl: '', videoBusy: false, videoError: '', videoResult: null,
  mediaStream: null, mediaRecorder: null, chunks: [], recording: false,
  videoConsent: false, videoElapsed: 0, videoCfg: null, videoCfgLoading: false
};
try {
  const sv = JSON.parse(localStorage.getItem(KEY) || 'null');
  if (sv) {
    S.choices = sv.choices || {}; S.subjects = sv.subjects || {}; S.rank = sv.rank || ''; S.challenge = sv.challenge == null ? null : !!sv.challenge;
    S.market = sv.market === 'abroad' ? 'abroad' : 'iran';
  }
} catch (e) { /* ignore */ }
function save() {
  try { localStorage.setItem(KEY, JSON.stringify({ choices: S.choices, subjects: S.subjects, rank: S.rank, challenge: S.challenge, market: S.market })); } catch (e) { /* ignore */ }
}
const byId = id => S.majors.find(m => m.id === id);
const groups = () => (S.test ? S.test.groups : []);
const answeredCount = () => groups().filter(g => S.choices[g.id] != null).length;
const subjectsDone = () => !!S.quiz && S.quiz.areas.length > 0 && S.quiz.areas.every(a => S.subjects[a.id] != null);
const testDone = () => groups().length > 0 && answeredCount() === groups().length;
const confPill = c => { const x = CONF[c] || CONF.low; return `<span class="pill ${x[0]}">${x[1]}</span>`; };

/* ============ نمودار رادار (شش‌ضلعی هالند) ============ */
const CX = 180, CY = 165, R = 100;
const ang = i => -Math.PI / 2 + i * 2 * Math.PI / LETTERS.length;
const pt = (i, v) => [CX + Math.cos(ang(i)) * R * v, CY + Math.sin(ang(i)) * R * v];
const poly = vec => vec.map((v, i) => pt(i, v).map(n => n.toFixed(1)).join(',')).join(' ');
function buildRadar() {
  let s = '';
  [.25, .5, .75, 1].forEach(r => { s += `<polygon class="ring-l" points="${poly(LETTERS.map(() => r))}"/>`; });
  LETTERS.forEach((t, i) => {
    const [x, y] = pt(i, 1), [lx, ly] = pt(i, 1.3), c = Math.cos(ang(i));
    const a = Math.abs(c) < .3 ? 'middle' : (c > 0 ? 'start' : 'end');
    const ox = Math.abs(c) < .3 ? 0 : (c > 0 ? -14 : 14);
    s += `<line class="axis" x1="${CX}" y1="${CY}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>`;
    s += `<text x="${(lx + ox).toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="${a}"><tspan x="${(lx + ox).toFixed(1)}" dy="-0.2em">${t.l[0]}</tspan><tspan x="${(lx + ox).toFixed(1)}" dy="1.25em">${t.l[1]}</tspan></text>`;
  });
  s += `<polygon class="m" id="polyM" points="${poly(LETTERS.map(() => .01))}"/><polygon class="u" id="polyU" points="${poly(LETTERS.map(() => .16))}"/><g id="dots"></g>`;
  $('#radar').innerHTML = s;
}
const layer = { u: { cur: LETTERS.map(() => .16), raf: 0 }, m: { cur: LETTERS.map(() => .01), raf: 0 } };
function tween(key, to, el) {
  const L = layer[key]; cancelAnimationFrame(L.raf);
  const from = L.cur.slice(); const t0 = performance.now(), dur = reduce ? 0 : 420;
  const step = now => {
    const p = dur ? Math.min(1, (now - t0) / dur) : 1, e = 1 - Math.pow(1 - p, 3);
    L.cur = from.map((f, i) => f + (to[i] - f) * e);
    $(el).setAttribute('points', poly(L.cur));
    if (key === 'u') dots();
    if (p < 1) L.raf = requestAnimationFrame(step);
  };
  L.raf = requestAnimationFrame(step);
}
function dots() { $('#dots').innerHTML = layer.u.cur.map((v, i) => { const [x, y] = pt(i, v); return `<circle class="dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.5"/>`; }).join(''); }
const shape = v => .12 + .88 * v;
function updateRadar() {
  const has = answeredCount() > 0 && S.profile;
  tween('u', LETTERS.map(l => has ? shape(S.profile[l.k]) : .16), '#polyU');
  if (has) {
    const vals = LETTERS.map(l => S.profile[l.k]);
    if (Math.max(...vals) - Math.min(...vals) < 0.15) {
      $('#radarCap').textContent = 'هنوز گرایش مشخصی دیده نمی‌شود؛ نمودار فقط تفاوت علاقه‌هایت را نشان می‌دهد.';
    } else {
      const best = LETTERS.reduce((a, b) => (S.profile[b.k] > S.profile[a.k] ? b : a));
      $('#radarCap').textContent = `قوی‌ترین گرایش تا اینجا: ${best.n}.`;
    }
  } else {
    $('#radarCap').textContent = 'با هر پاسخ، این نمودار شکل می‌گیرد.';
  }
}
function overlay(id) {
  const el = $('#polyM'); const m = id && byId(id);
  if (!m) { el.classList.remove('on'); return; }
  el.classList.add('on'); tween('m', LETTERS.map(l => shape(m.profile[l.k])), '#polyM');
}
let profSeq = 0;
async function refreshProfile() {
  const seq = ++profSeq;
  try {
    const r = await api('/api/interest-test/score', { choices: S.choices });
    if (seq === profSeq) { S.profile = r.riasec; updateRadar(); }
  } catch (e) { toast('محاسبه‌ی نمودار انجام نشد.'); }
}

/* ============ وزن‌ها ============ */
function ensureWeights() {
  const fit = [];
  if (testDone()) fit.push('interest');
  if (subjectsDone()) fit.push('subject');
  const metricKeys = METRICS.map(m => m[0]), keys = [...fit, ...metricKeys];
  const same = S.weights && Object.keys(S.weights).length === keys.length && keys.every(k => k in S.weights);
  if (!same) {
    const perFit = fit.length === 1 ? 0.3 : 0.2, share = perFit * fit.length, each = (1 - share) / metricKeys.length;
    S.weights = {};
    fit.forEach(k => { S.weights[k] = perFit; });
    metricKeys.forEach(k => { S.weights[k] = each; });
  }
}
let wSeq = 0, wTimer = null;
function onSlider(el) {
  const key = el.dataset.key, value = Number(el.value) / 100;
  $(`#wv-${key}`).textContent = fa(Math.round(value * 100)) + '٪';
  clearTimeout(wTimer);
  wTimer = setTimeout(async () => {
    const seq = ++wSeq;
    try {
      const r = await api('/api/weights/rebalance', { weights: S.weights, key, value });
      if (seq !== wSeq) return;
      S.weights = r.weights; paintSliders();
    } catch (e) { toast('تغییر وزن انجام نشد.'); }
  }, 120);
}
function paintSliders() {
  Object.entries(S.weights).forEach(([k, v]) => {
    const input = $(`#w-${k}`), out = $(`#wv-${k}`);
    if (input) input.value = String(Math.round(v * 100));
    if (out) out.textContent = fa(Math.round(v * 100)) + '٪';
  });
}

/* ============ ویدیو، رونویسی فارسی و شباهت چهره ============ */
const VIDEO_PROMPTS = [
  'کدام درس‌ها را بیشتر دوست داری و چرا؟',
  'دوست داری در آینده چه کاری انجام بدهی؟',
  'یک پروژه یا کاری که از انجامش لذت بردی چه بود؟',
  'برای انتخاب رشته بیشتر چه چیزی نگرانت می‌کند؟'
];
const VIDEO_MIMES = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4'];
const MAX_RECORD_SECONDS = 60;
const vTimerState = { tick: null, ctx: null, raf: 0 };

function videoLimit() { return Math.min(MAX_RECORD_SECONDS, (S.videoCfg && S.videoCfg.max_seconds) || MAX_RECORD_SECONDS); }
const clock = s => `${fa(Math.floor(s / 60))}:${String(s % 60).replace(/\d/g, d => '۰۱۲۳۴۵۶۷۸۹'[d]).padStart(2, '۰')}`;

async function loadVideoStatus() {
  if (S.videoCfg || S.videoCfgLoading) return;
  S.videoCfgLoading = true;
  try { S.videoCfg = await api('/api/video/status'); } catch (e) { S.videoCfg = { stt_ready: false, face_ready: false, max_seconds: MAX_RECORD_SECONDS }; }
  S.videoCfgLoading = false;
  if (S.step === 4 && !S.recording) render();
}

function stopMeter() {
  cancelAnimationFrame(vTimerState.raf);
  if (vTimerState.ctx) { try { vTimerState.ctx.close(); } catch (e) { /* ignore */ } vTimerState.ctx = null; }
}
function startMeter(stream) {
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC || !stream.getAudioTracks().length) return;
    const ctx = new AC(), src = ctx.createMediaStreamSource(stream), an = ctx.createAnalyser();
    an.fftSize = 512; src.connect(an); vTimerState.ctx = ctx;
    const buf = new Uint8Array(an.fftSize);
    const loop = () => {
      an.getByteTimeDomainData(buf);
      let peak = 0; for (const b of buf) peak = Math.max(peak, Math.abs(b - 128));
      const el = $('#vmeter i'); if (el) el.style.width = Math.min(100, Math.round(peak / 64 * 100)) + '%';
      vTimerState.raf = requestAnimationFrame(loop);
    };
    loop();
  } catch (e) { /* the meter is optional */ }
}

function stopCamera() {
  clearInterval(vTimerState.tick); vTimerState.tick = null;
  stopMeter();
  if (S.mediaRecorder && S.mediaRecorder.state !== 'inactive') {
    S.mediaRecorder.onstop = null;           // leaving the page: don't build a blob nobody asked for
    try { S.mediaRecorder.stop(); } catch (e) { /* ignore */ }
  }
  if (S.mediaStream) { S.mediaStream.getTracks().forEach(t => t.stop()); S.mediaStream = null; }
  S.recording = false;
}

function setVideoBlob(blob) {
  if (S.videoUrl) URL.revokeObjectURL(S.videoUrl);
  S.videoBlob = blob; S.videoUrl = URL.createObjectURL(blob); S.videoResult = null; S.videoError = '';
  const maxMb = (S.videoCfg && S.videoCfg.max_upload_mb) || 40;
  if (blob.size > maxMb * 1024 * 1024) {
    S.videoError = `حجم ویدیو بیشتر از ${fa(maxMb)} مگابایت است؛ ویدیوی کوتاه‌تری انتخاب کن.`;
    S.videoBlob = null;
  }
}

async function startCameraAndRecord() {
  S.videoError = '';
  if (!S.videoConsent) { S.videoError = 'برای ضبط، اول با پردازش موقت صدا و تصویر موافقت کن.'; render(); return; }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
    S.videoError = 'این مرورگر ضبط ویدیو را پشتیبانی نمی‌کند، یا صفحه با https/localhost باز نشده است. می‌توانی به‌جای ضبط، یک فایل ویدیو انتخاب کنی.';
    render(); return;
  }
  try {
    S.mediaStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: { echoCancellation: true, noiseSuppression: true }
    });
  } catch (err) {
    S.videoError = err && err.name === 'NotFoundError'
      ? 'دوربین یا میکروفون پیدا نشد.'
      : 'دسترسی به دوربین یا میکروفون داده نشد. در تنظیمات مرورگر اجازه بده و دوباره امتحان کن.';
    render(); return;
  }
  const mime = VIDEO_MIMES.find(m => MediaRecorder.isTypeSupported(m)) || '';
  let rec;
  try {
    rec = new MediaRecorder(S.mediaStream, mime ? { mimeType: mime, videoBitsPerSecond: 1500000, audioBitsPerSecond: 96000 } : undefined);
  } catch (err) { stopCamera(); S.videoError = 'ضبط ویدیو در این مرورگر شروع نشد.'; render(); return; }
  S.mediaRecorder = rec; S.chunks = []; S.videoElapsed = 0;
  rec.ondataavailable = e => { if (e.data && e.data.size > 0) S.chunks.push(e.data); };
  rec.onstop = () => {
    const chunks = S.chunks, type = rec.mimeType || mime || 'video/webm';
    stopCamera();
    if (chunks.length) setVideoBlob(new Blob(chunks, { type })); else S.videoError = 'چیزی ضبط نشد. دوباره امتحان کن.';
    render();
  };
  S.recording = true;
  render();                                   // creates #liveVid; only now can the stream be attached
  const live = $('#liveVid');
  if (live) { live.srcObject = S.mediaStream; live.play().catch(() => {}); }
  startMeter(S.mediaStream);
  rec.start(1000);
  vTimerState.tick = setInterval(() => {
    S.videoElapsed += 1;
    const t = $('#vtimer'); if (t) t.textContent = `${clock(S.videoElapsed)} / ${clock(videoLimit())}`;
    if (S.videoElapsed >= videoLimit()) stopRecording();
  }, 1000);
}

function stopRecording() {
  if (S.mediaRecorder && S.mediaRecorder.state === 'recording') S.mediaRecorder.stop();
}

async function analyzeRecordedVideo() {
  if (!S.videoBlob || S.videoBusy) return;
  S.videoBusy = true; S.videoError = ''; S.videoResult = null; render();
  try {
    const fd = new FormData();
    const t = S.videoBlob.type || '';
    const ext = /mp4/.test(t) ? 'mp4' : /quicktime/.test(t) ? 'mov' : 'webm';
    fd.append('video', S.videoBlob, `intro.${ext}`);
    const res = await fetch('/api/video/analyze', { method: 'POST', body: fd });
    let data = null; try { data = await res.json(); } catch (e) { /* not json */ }
    if (!res.ok) throw new Error((data && typeof data.detail === 'string' && data.detail) || 'تحلیل ویدیو انجام نشد.');
    S.videoResult = data;
  } catch (err) {
    S.videoError = err instanceof TypeError ? 'اتصال به سرور برقرار نشد.' : (err.message || 'تحلیل ویدیو انجام نشد.');
  } finally {
    S.videoBusy = false; render();
  }
}

function resetVideo() {
  stopCamera();
  if (S.videoUrl) URL.revokeObjectURL(S.videoUrl);
  S.videoBlob = null; S.videoUrl = ''; S.videoResult = null; S.videoError = ''; S.videoBusy = false;
}

function videoResultHtml(vr, compact) {
  const transcript = vr.transcript
    ? `<div class="vtext" dir="rtl">${esc(vr.transcript)}</div>
       <div class="chips" style="margin:8px 0 0"><button type="button" class="btn ghost sm" data-act="vcopy">کپی متن</button></div>
       ${!compact && vr.segments && vr.segments.length > 1 ? `<details class="used"><summary>متن به‌همراه زمان</summary><div class="vsegs">${vr.segments.map(s => `<div><span class="num vtime">${clock(Math.floor(s.start))}</span> ${esc(s.text)}</div>`).join('')}</div></details>` : ''}`
    : `<p class="src">${esc(vr.transcript_error || 'چیزی در صدا تشخیص داده نشد.')}</p>`;
  const top = vr.lookalikes && vr.lookalikes.length ? vr.lookalikes[0].similarity_pct || 1 : 1;
  const look = vr.lookalikes && vr.lookalikes.length
    ? `<div class="vlist">${vr.lookalikes.map(x => `<div class="vitem vlook"><span class="vrank num">${fa(x.rank)}</span><b>${esc(x.name_fa)}</b><span class="num">${fa(x.similarity_pct)}٪</span><div class="bar" style="grid-column:1/-1"><i style="--w:${Math.max(6, Math.round(x.similarity_pct / top * 100))}%"></i></div></div>`).join('')}</div>
       <p class="src" style="margin-top:6px">عدد، شباهت ظاهری است و معمولاً حتی برای «شبیه‌ترین» رشته هم کم است؛ ترتیب مهم‌تر از عدد است.</p>`
    : `<p class="src">${esc(vr.face_error || 'شباهتی محاسبه نشد.')}</p>`;
  return `<div class="vgrid">
    <div class="vbox"><h3>رونویسی فارسی صدا</h3>${transcript}</div>
    <div class="vbox"><h3>شباهت چهره با رشته‌ها (فقط سرگرمی)</h3>${look}
      <p class="src" style="margin-top:8px">${esc(vr.disclaimer || '')}</p></div>
  </div>`;
}

function videoHtml() {
  loadVideoStatus();
  const cfg = S.videoCfg, limit = videoLimit();
  const warn = cfg && (!cfg.stt_ready || !cfg.face_ready)
    ? `<div class="callout">${!cfg.stt_ready ? 'تبدیل گفتار به متن روی سرور آماده نیست. ' : ''}${!cfg.face_ready ? 'مقایسه‌ی چهره روی سرور آماده نیست.' : ''}</div>` : '';
  const preview = S.recording
    ? `<video id="liveVid" class="vpreview" autoplay muted playsinline></video>
       <div class="vlive"><span class="vdot" aria-hidden="true"></span><b>در حال ضبط</b><span id="vtimer" class="num">${clock(S.videoElapsed || 0)} / ${clock(limit)}</span>
         <span id="vmeter" class="vmeter" title="سطح صدای میکروفون"><i></i></span></div>`
    : (S.videoUrl && S.videoBlob ? `<video class="vpreview" src="${esc(S.videoUrl)}" controls playsinline></video>` : '');
  const idle = !S.recording && !S.videoBusy;
  return `<h2>ضبط ویدیو: تبدیل گفتار فارسی و شباهت چهره</h2>
  <p class="lead">یک ویدیوی کوتاه (حداکثر ${fa(limit)} ثانیه) از خودت بگیر و به فارسی صحبت کن. متن گفته‌هایت نوشته می‌شود و یک مقایسه‌ی سرگرم‌کننده‌ی چهره هم انجام می‌شود. این مرحله اختیاری است و روی پیشنهاد رشته‌ها اثری ندارد.</p>
  ${warn}
  <div class="vprompts"><b>چه بگویم؟</b><ul>${VIDEO_PROMPTS.map(p => `<li>${p}</li>`).join('')}</ul></div>
  <label class="vconsent"><input type="checkbox" id="vconsent" ${S.videoConsent ? 'checked' : ''} ${S.recording || S.videoBusy ? 'disabled' : ''}>
    <span>موافقم صدا و چهره‌ام فقط برای همین تحلیل، موقت پردازش شود. ویدیو، صدا و متن روی سرور ذخیره نمی‌شود و بعد از پردازش پاک می‌شود. (اگر زیر ۱۸ سال داری، با اطلاع والدین‌ات استفاده کن.)</span></label>
  <div class="vrec">
    ${preview}
    <div class="chips" style="margin:0">
      ${!S.recording
        ? `<button type="button" class="btn primary sm" data-act="vrec_start" ${S.videoConsent && !S.videoBusy ? '' : 'disabled'}>${S.videoBlob ? 'ضبط دوباره' : 'شروع ضبط ویدیو'}</button>
           <label class="btn sm ${S.videoConsent && !S.videoBusy ? '' : 'is-disabled'}">انتخاب فایل ویدیو<input type="file" id="vfile" accept="video/*" hidden ${S.videoConsent && !S.videoBusy ? '' : 'disabled'}></label>`
        : '<button type="button" class="btn sm" data-act="vrec_stop">پایان ضبط</button>'}
      ${S.videoBlob && idle
        ? '<button type="button" class="btn primary sm" data-act="vanalyze">تبدیل صدا به متن و بررسی شباهت چهره</button>' : ''}
    </div>
    ${S.videoBusy ? '<p class="src" role="status">در حال پردازش… بسته به طول ویدیو و سرعت سرور ممکن است تا یکی دو دقیقه طول بکشد؛ صفحه را نبند.</p>' : ''}
    <div class="err" role="alert">${S.videoError ? esc(S.videoError) : ''}</div>
    ${S.videoResult ? videoResultHtml(S.videoResult, false) : ''}
  </div>
  <div class="nav">
    <button type="button" class="btn ghost" data-act="vback" ${S.videoBusy ? 'disabled' : ''}>قبلی</button>
    <span class="hint"></span>
    ${S.videoResult ? '' : '<button type="button" class="btn ghost" data-act="vskip">رد کردن این مرحله</button>'}
    <button type="button" class="btn primary" data-act="vnext" ${S.videoBusy || S.recording ? 'disabled' : ''}>ادامه به نتیجه</button>
  </div>`;
}

/* ============ مراحل ============ */
const STEPS = ['علایق', 'درس‌ها', 'اولویت‌ها', 'رتبه', 'ویدیو', 'نتیجه'];
function paintSteps() {
  $('#steps').innerHTML = STEPS.map((n, i) => `<li class="${i < S.step ? 'done' : ''}" ${i === S.step ? 'aria-current="step"' : ''}><button type="button" data-act="step" data-i="${i}" ${i > S.step && !(i === 5 && S.results) ? 'disabled' : ''}><b class="num">${fa(i + 1)}</b>${n}</button></li>`).join('');
}
function render() {
  const st = $('#stage'); st.style.animation = 'none'; void st.offsetWidth; st.style.animation = '';
  if (S.status && S.status.majors === 0) {
    st.innerHTML = `<div class="empty"><b>${esc(S.status.message)}</b><br>تا وقتی داده‌ی تأییدشده نداشته باشیم، پیشنهادی نمی‌دهیم؛ پیشنهاد بدون داده‌ی درست، گمراه‌کننده است.</div>`;
    $('#steps').innerHTML = '';
    return;
  }
  if (S.step === 2) ensureWeights();
  st.innerHTML = S.step === 0 ? qHtml() : S.step === 1 ? subjHtml() : S.step === 2 ? prioHtml() : S.step === 3 ? rankHtml() : S.step === 4 ? videoHtml() : resultsHtml();
  paintSteps();
  if (S.step === 3) { const r = $('#rank'); if (r && matchMedia('(pointer:fine)').matches) r.focus(); }
}
function qHtml() {
  const list = groups(), n = list.length;
  if (!n) return '<div class="empty">در حال بارگذاری…</div>';
  const g = list[S.qi], chosen = S.choices[g.id], done = chosen != null;
  return `<div class="qhead"><span class="qcount">بخش ${fa(S.qi + 1)} از ${fa(n)} <span class="badge">آزمایشی و تأییدنشده</span></span><div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="${n}" aria-valuenow="${S.qi + (done ? 1 : 0)}"><i style="--w:${(S.qi + (done ? 1 : 0)) / n * 100}%"></i></div></div>
  <h2 class="qtitle" id="qt">${esc(g.prompt)}</h2>
  <p class="lead" style="margin-top:-6px">از بین این شش جمله فقط یکی را انتخاب کن: همانی که بیشتر از همه شبیه توست.</p>
  <div class="opts" role="group" aria-labelledby="qt">${g.items.map((it, i) => `<button type="button" class="opt" data-act="pick" data-i="${i}" aria-pressed="${chosen === it.id}"><span class="k num">${fa(i + 1)}</span><span>${esc(it.text)}</span></button>`).join('')}</div>
  <div class="nav"><button type="button" class="btn ghost" data-act="back" ${S.qi === 0 ? 'disabled' : ''}>قبلی</button><span class="hint">کلیدهای ۱ تا ۶ هم کار می‌کنند</span><button type="button" class="btn ghost" data-act="skiptest">بدون تست ادامه بده</button><button type="button" class="btn" data-act="next" ${done ? '' : 'disabled'}>بعدی</button></div>
  <p class="note">این تست آزمایشی است و هنوز اعتبار علمی ندارد؛ جایش بعداً یک تست معتبر می‌آید.</p>`;
}
function subjHtml() {
  const q = S.quiz;
  if (!q) return '<div class="empty">در حال بارگذاری…</div>';
  const rows = q.areas.map(a => `<div class="srow"><div><b>${esc(a.label)}</b> <span class="src">${esc(a.hint)}</span></div><div class="seg" role="group" aria-label="${esc(a.label)}">${q.scale.map((t, i) => `<button type="button" class="chip" data-act="srate" data-id="${esc(a.id)}" data-v="${i}" aria-pressed="${S.subjects[a.id] === i}">${esc(t)}</button>`).join('')}</div></div>`).join('');
  return `<h2>کدام درس‌ها و فعالیت‌ها را بیشتر دوست داری؟</h2>
  <p class="lead">برای هر مورد بگو چقدر به آن علاقه داری. تست قبلی درباره‌ی «جنس علایق» بود؛ ولی رشته‌هایی مثل کامپیوتر، برق و شیمی علایق مشابه دارند و در «درس‌هایشان» خیلی فرق دارند. این بخش همین تفاوت را می‌سنجد.</p>
  <div class="subj">${rows}</div>
  <div class="nav"><button type="button" class="btn ghost" data-act="back">قبلی</button><span class="hint">به همه‌چیز «خیلی زیاد» گفتن اثری ندارد؛ فقط تفاوت بین علاقه‌هایت مهم است.</span><button type="button" class="btn ghost" data-act="skipsubj">بدون این مرحله ادامه بده</button><button type="button" class="btn primary" id="subjNext" data-act="subjnext" ${subjectsDone() ? '' : 'disabled'}>بعدی</button></div>
  <p class="note">این بخش هم آزمایشی است؛ فقط شکل علاقه‌ات را با درس‌هایی که شغل‌های هر رشته لازم دارند مقایسه می‌کند.</p>`;
}
function prioHtml() {
  const rows = Object.keys(S.weights).map(k => {
    const pct = Math.round(S.weights[k] * 100);
    return `<div class="slider-row"><label for="w-${k}">${esc(LABEL[k] || k)}</label><input type="range" id="w-${k}" data-key="${k}" min="0" max="100" step="1" value="${pct}" aria-label="وزن ${esc(LABEL[k] || k)}"><b class="num" id="wv-${k}">${fa(pct)}٪</b></div>`;
  }).join('');
  return `<h2>چه چیزهایی برایت مهم‌تر است؟</h2>
  <p class="lead">وزن هر معیار را تنظیم کن. جمع همه‌ی وزن‌ها همیشه ۱۰۰٪ می‌ماند؛ با بالا بردن یکی، بقیه کم می‌شوند.${testDone() ? '' : ' (چون تست رغبت را کامل نکردی، رغبت در حساب نیست.)'}${subjectsDone() ? '' : ' (چون بخش درس‌ها را کامل نکردی، هم‌خوانی درسی در حساب نیست.)'}</p>
  <div class="chips" role="group" aria-label="بازار">${MARKETS.map(([k, t]) => `<button type="button" class="chip" data-act="market" data-k="${k}" aria-pressed="${S.market === k}">${t}</button>`).join('')}</div>
  <div class="sliders">${rows}</div>
  <h3 style="margin-top:20px;font-size:1rem">رشته‌ی چالشی می‌خواهی؟</h3>
  <p class="lead" style="margin-top:2px">اگر بله، رشته‌ی سخت‌تر امتیاز بیشتری می‌گیرد؛ اگر نه، رشته‌ی آسان‌تر.</p>
  <div class="chips" role="group" aria-label="چالشی بودن"><button type="button" class="chip" data-act="challenge" data-k="yes" aria-pressed="${S.challenge === true}">بله، چالشی</button><button type="button" class="chip" data-act="challenge" data-k="no" aria-pressed="${S.challenge === false}">نه، آسان‌تر</button></div>
  <div class="nav"><button type="button" class="btn ghost" data-act="back">قبلی</button><span class="hint"></span><button type="button" class="btn primary" data-act="toRank" ${S.challenge == null ? 'disabled' : ''}>بعدی</button></div>`;
}
function rankHtml() {
  return `<h2>رتبه‌ات چند است؟</h2>
  <p class="lead">رشته‌هایی که با رتبه‌ات دست‌یافتنی نیستند پایین‌تر می‌آیند و برچسب می‌خورند (حذف نمی‌شوند). اگر رتبه نداری، می‌توانی ردش کنی.</p>
  <div class="fields"><label for="rank">رتبه</label><input id="rank" inputmode="numeric" autocomplete="off" placeholder="مثلاً ۱۸۰۰" value="${esc(S.rank ? fa(S.rank).replace(/٬/g, '') : '')}"></div>
  <div class="err" id="rankErr" role="alert"></div>
  <p class="note">رتبه‌ی قبولی هر رشته فعلاً یک عدد تقریبی است، نه رتبه‌ی هر دانشگاه و سهمیه.</p>
  <div class="nav"><button type="button" class="btn ghost" data-act="back">قبلی</button><span class="hint"></span><button type="button" class="btn ghost" data-act="skiprank">بدون رتبه ادامه بده</button><button type="button" class="btn primary" data-act="go">نمایش رشته‌ها</button></div>`;
}
function resultsHtml() {
  if (S.error) return `<div class="callout risk"><b>نتیجه ساخته نشد:</b> ${esc(S.error)}</div><div class="nav"><button type="button" class="btn ghost" data-act="back">تغییر رتبه</button></div>`;
  if (!S.results) return '<div class="empty">در حال محاسبه…</div>';
  const res = S.results, ranked = res.ranked;
  const reachableCount = ranked.filter(r => r.reachable).length;
  const rows = ranked.filter(r => S.filter === 'all' || r.reachable);
  const chips = S.noRank ? '<div style="height:14px"></div>' : `<div class="chips" role="group" aria-label="فیلتر">${[['all', 'همه', ranked.length], ['reach', 'دست‌یافتنی', reachableCount]].map(([k, t, c]) => `<button type="button" class="chip" data-act="filter" data-k="${k}" aria-pressed="${S.filter === k}">${t} <span class="num">${fa(c)}</span></button>`).join('')}</div>`;
  const v = res.verdict || { kind: 'none', picks: [] };
  const notes = res.notes
    .filter(n => !(v.kind === 'close' && n.includes('نزدیک است')) && !(v.kind === 'fragile' && n.includes('شکننده است')) && !(v.kind === 'poor_fit' && n.includes('هم‌خوانی بالایی ندارد')))
    .map(n => `<div class="callout">${esc(n)}</div>`).join('');
  const used = Object.entries(res.weights_used).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<div class="kv"><span>${esc(LABEL[k] || k)}</span><div class="bar"><i style="--w:${v * 100}%"></i></div><span class="num">${fa(Math.round(v * 100))}٪</span></div>`).join('');
  const videoSummary = S.videoResult ? videoResultHtml(S.videoResult, true) : '';
  return `<div class="rhead"><h2>رشته‌های مناسب تو</h2>${res.demo ? '<span class="badge" style="background:var(--risk-soft);color:var(--risk)">داده‌ی آزمایشی</span>' : ''}</div>
  <p class="lead">${S.noRank ? 'رتبه وارد نشد؛ دست‌یافتنی بودن بررسی نشده است.' : `بر اساس رتبه‌ی ${fa(S.rank)}.`} ${MARKETS.find(m => m[0] === S.market)[1]}.</p>
  ${verdictHtml(res)}
  ${videoSummary}
  ${notes}
  <details class="used"><summary>وزن‌هایی که واقعاً حساب شد</summary><p class="note" style="margin-top:6px">اگر چند معیار نزدیک به هم (بیکاری، تقاضا، امنیت شغلی) را زیاد کنی، وزنشان کمی کم می‌شود تا یک چیز چندبار شمرده نشود.</p>${used}</details>
  ${chips}
  <div class="list">${rows.length ? rows.map(rowHtml).join('') : '<div class="empty">در این دسته رشته‌ای نیست.</div>'}</div>
  <div class="nav"><button type="button" class="btn ghost" data-act="back">تغییر رتبه</button><span class="hint"></span><button type="button" class="btn" data-act="restart">شروع دوباره</button></div>`;
}

function verdictHtml(res) {
  const v = res.verdict;
  if (!v || !res.ranked.length) return '';
  const by = id => res.ranked.find(r => r.major_id === id);
  if (v.kind === 'none') return '<div class="verdict warn"><h3>با رتبه‌ات هیچ‌کدام دست‌یافتنی نیست</h3><p>فهرست زیر فقط برای دیدن نزدیک‌ترین رشته‌هاست؛ چیزی را پیشنهاد نمی‌کنیم.</p></div>';
  if (v.kind === 'poor_fit') return '<div class="verdict warn"><h3>علایق تو با رشته‌های این گروه هم‌خوانی بالایی ندارد</h3><p>این ابزار فقط رشته‌های گروه ریاضی و فنی را بررسی می‌کند و برای علایقی که نشان دادی هیچ‌کدام از آن‌ها مناسب نیست. فهرست زیر فقط بر اساس اولویت‌هایت (درآمد، بازار کار و…) مرتب شده، نه علایقت؛ پیشنهاد نمی‌کنیم فقط بر اساس آن تصمیم بگیری. اگر نتیجه‌ی تست درست است، رشته‌های گروه‌های دیگر را هم بررسی کن.</p></div>';
  const picks = v.picks.map(by).filter(Boolean); if (!picks.length) return '';
  const names = picks.map(p => `«${esc(p.name_fa)}»`);
  const top = picks[0];
  const reasons = top.why.length ? ` چون ${top.why.map(w => esc(LABEL[w.metric] || w.metric)).join(' و ')} بیشترین اثر را داشتند.` : '';
  let title, text;
  if (v.kind === 'clear') { title = `پیشنهاد ما: ${names[0]}`; text = `بر اساس وزن‌هایی که دادی این رشته در صدر است.${reasons}`; }
  else if (v.kind === 'close') { title = `دو رشته تقریباً برابرند: ${names.join(' و ')}`; text = 'اختلافشان آن‌قدر نیست که بشود یکی را قطعی پیشنهاد کرد؛ بین این‌ها تصمیم با خودت است. بهتر است جزئیاتشان را کنار هم ببینی.'; }
  else { title = `پیشنهاد با احتیاط: ${names[0]}`; text = `این رشته اول شد، اما با تغییر کوچک وزن‌ها جایگاه اول عوض می‌شود؛ بهتر است ${names.join(' و ')} را با هم مقایسه کنی.`; }
  const bestUni = !S.noRank && top.universities && top.universities[0] && top.universities[0].reachable ? top.universities[0] : null;
  const extra = `${jobsLine(top, 4)}${bestUni ? `<p class="src" style="margin:2px 0 0">بهترین دانشگاهی که رتبه‌ات می‌رسد: ${esc(bestUni.name_fa)} (رتبه‌ی قبولی تقریبی ${fa(bestUni.cutoff_rank)}).</p>` : ''}`;
  const low = v.low_confidence ? '<p class="src" style="margin-top:6px">داده‌ی رشته‌ی اول اطمینان کمی دارد؛ پیش از تصمیم، عددهایش را در جزئیات ببین.</p>' : '';
  const cmp = picks.length > 1 ? `<button type="button" class="btn sm" data-act="cmppicks" data-ids="${picks.map(p => esc(p.major_id)).join(',')}">مقایسه‌ی همین‌ها</button>` : '';
  return `<div class="verdict ${v.kind === 'clear' ? '' : 'warn'}"><h3>${title}</h3><p>${text}</p>${extra}${low}<div class="acts" style="margin-top:10px"><button type="button" class="btn sm" data-act="detail" data-id="${esc(top.major_id)}">جزئیات ${esc(top.name_fa)}</button>${cmp}</div></div>`;
}
const FIT = { high: ['safe', 'هم‌خوانی رغبت: زیاد'], medium: ['target', 'هم‌خوانی رغبت: متوسط'], low: ['dream', 'هم‌خوانی رغبت: کم'] };
const subjectPill = r => (r.subject_label && FIT[r.subject_label] ? `<span class="pill ${FIT[r.subject_label][0]}">${FIT[r.subject_label][1].replace('رغبت', 'درسی')}</span>` : '');
const fitPill = r => (r.interest_label && FIT[r.interest_label] ? `<span class="pill ${FIT[r.interest_label][0]}">${FIT[r.interest_label][1]}</span>` : '');
function jobsLine(r, n = 3) {
  return r.jobs && r.jobs.length ? `<p class="src" style="margin:4px 0 0">شغل‌های مرتبط: ${r.jobs.slice(0, n).map(j => esc(j.title_fa)).join('، ')}</p>` : '';
}
function uniLine(r) {
  if (S.noRank || !r.universities) return '';
  const n = r.universities.filter(u => u.reachable).length;
  return n ? `<p class="src" style="margin:2px 0 0">${fa(n)} دانشگاه با رتبه‌ات قابل‌قبول است.</p>` : '';
}
function rowHtml(r) {
  const on = S.compare.includes(r.major_id);
  const why = r.why.length ? `بیشترین اثر: ${r.why.map(w => esc(LABEL[w.metric] || w.metric)).join('، ')}` : 'از معیارهای انتخابی‌ات امتیازی نگرفت';
  const reach = S.noRank ? '' : (r.reachable ? '<span class="pill safe">دست‌یافتنی</span>' : '<span class="pill dream">دور از رتبه‌ات</span>');
  const miss = r.missing_metrics.length ? '<span class="pill target">داده‌ی ناقص</span>' : '';
  return `<article class="mj" data-id="${esc(r.major_id)}">
    <div class="pos num" aria-label="جایگاه ${fa(r.position)}">${fa(r.position)}</div>
    <div><h3>${esc(r.name_fa)}</h3><p class="sub">${why}</p>${jobsLine(r)}${uniLine(r)}<div class="meta">${reach}${fitPill(r)}${subjectPill(r)}${confPill(r.confidence)}${miss}</div></div>
    <div class="acts"><button type="button" class="btn sm" data-act="detail" data-id="${esc(r.major_id)}">جزئیات</button><button type="button" class="btn sm" data-act="cmp" data-id="${esc(r.major_id)}" aria-pressed="${on}">${on ? 'در مقایسه' : 'مقایسه'}</button></div>
  </article>`;
}

/* ============ جزئیات و مقایسه ============ */
let lastFocus = null;
function openSheet(html, wide) {
  lastFocus = document.activeElement;
  $('#sheet').className = 'sheet' + (wide ? ' wide' : '');
  $('#sheetBody').innerHTML = html; $('#ov').hidden = false; document.body.style.overflow = 'hidden';
  $('#sheetClose').focus();
}
function closeSheet() {
  if ($('#ov').hidden) return;
  $('#ov').hidden = true; document.body.style.overflow = ''; overlay(null);
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
function detailHtml(id) {
  const m = byId(id), r = S.results && S.results.ranked.find(x => x.major_id === id);
  if (!m || !r) return '';
  const contrib = Object.entries(r.contributions).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1])
    .map(([k, v]) => `<div class="kv"><span>${esc(LABEL[k] || k)}</span><div class="bar"><i style="--w:${r.score ? v / r.score * 100 : 0}%"></i></div><span class="num">${fa(Math.round(r.score ? v / r.score * 100 : 0))}٪</span></div>`).join('');
  const weighted = Object.keys(S.results.weights_used).filter(k => k !== 'interest' && S.results.weights_used[k] > 0);
  const metricRows = METRICS.map(([k, label]) => {
    const x = m.metrics[k];
    if (!x) return `<tr><td>${esc(label)}</td><td colspan="3" class="src">${weighted.includes(k) ? '<b>داده‌ی تأییدشده نداریم</b>' : 'داده‌ای نداریم'}</td></tr>`;
    return `<tr><td>${esc(label)}</td><td class="num">${fmt(x.value)}</td><td class="src">${esc(x.source)} · ${esc(x.date)}</td><td>${confPill(x.confidence)}</td></tr>`;
  }).join('');
  const prof = S.profile && testDone()
    ? `<h3>تو در برابر این رشته</h3>${LETTERS.map(t => `<div class="trow"><span>${t.n}</span><div class="tracks"><div class="bar user"><i style="--w:${S.profile[t.k] * 100}%"></i></div><div class="bar"><i style="--w:${m.profile[t.k] * 100}%"></i></div></div></div>`).join('')}<div class="legend"><span><i style="border-color:var(--muted)"></i>تو</span><span><i></i>این رشته (کد هالند ${esc(m.holland_code)})</span></div>` : '';
  const subjSec = S.quiz && subjectsDone() && m.knowledge
    ? `<h3>درس‌ها: تو در برابر این رشته</h3>${S.quiz.areas.map(a => `<div class="trow"><span>${esc(a.label)}</span><div class="tracks"><div class="bar user"><i style="--w:${S.subjects[a.id] / 4 * 100}%"></i></div><div class="bar"><i style="--w:${(m.knowledge[a.id] || 0) * 100}%"></i></div></div></div>`).join('')}<div class="legend"><span><i style="border-color:var(--muted)"></i>علاقه‌ی تو</span><span><i></i>اهمیت این درس برای شغل‌های رشته</span></div>`
    : '';
  const jobsSec = r.jobs && r.jobs.length
    ? `<h3>شغل‌های مرتبط</h3><div class="jobs">${r.jobs.map(j => `<div class="job"><b>${esc(j.title_fa)}</b> <span class="src">${esc(j.title_en)}${j.soc_code ? ' · ' + esc(j.soc_code) : ''}</span></div>`).join('')}</div><p class="src">منبع نگاشت: ${esc(r.jobs[0].source)}</p>`
    : '<h3>شغل‌های مرتبط</h3><p class="lead">برای این رشته هنوز نگاشت تأییدشده‌ی شغل نداریم.</p>';
  let uniSec = '';
  if (!S.noRank) {
    uniSec = r.universities && r.universities.length
      ? `<h3>دانشگاه‌هایی که با رتبه‌ات می‌توانی بیاوری</h3><p class="lead" style="margin-top:2px">اولین مورد بهترین دانشگاهی است که رتبه‌ات می‌رسد؛ دو مورد آخر کمی بالاتر از رتبه‌ی تو هستند.</p><div class="tbl-wrap"><table><thead><tr><th>دانشگاه</th><th>رتبه‌ی قبولی تقریبی</th><th>وضعیت</th><th>منبع و تاریخ</th></tr></thead><tbody>${r.universities.map(u => `<tr><td><b>${esc(u.name_fa)}</b></td><td class="num">${fa(u.cutoff_rank)}</td><td>${u.reachable ? '<span class="pill safe">قبول می‌شوی</span>' : '<span class="pill dream">رتبه‌ی بهتر لازم است</span>'}</td><td class="src">${esc(u.source)} · ${esc(u.date)} ${confPill(u.confidence)}</td></tr>`).join('')}</tbody></table></div>`
      : '<h3>دانشگاه‌ها</h3><p class="lead">برای این رشته هنوز رتبه‌ی قبولی تأییدشده‌ی دانشگاه‌ها را نداریم.</p>';
  }
  return `<h2 id="sheetTitle">${esc(m.name_fa)}</h2>
  <div class="meta" style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap"><span class="badge" style="background:var(--accent-soft);color:var(--accent)">جایگاه ${fa(r.position)}</span>${S.noRank ? '' : (r.reachable ? '<span class="pill safe">دست‌یافتنی</span>' : '<span class="pill dream">دور از رتبه‌ات</span>')}${fitPill(r)}${subjectPill(r)}${confPill(r.confidence)}${S.results.demo ? '<span class="badge" style="background:var(--risk-soft);color:var(--risk)">داده‌ی آزمایشی</span>' : ''}</div>
  <h3>چرا این جایگاه؟ (سهم هر معیار از امتیاز)</h3>${contrib || '<p class="lead">این رشته از معیارهای انتخابی‌ات امتیازی نگرفت.</p>'}
  <h3>عددهای این رشته (${MARKETS.find(x => x[0] === S.market)[1]})</h3>
  <div class="tbl-wrap"><table><thead><tr><th>معیار</th><th>مقدار</th><th>منبع و تاریخ</th><th>اطمینان</th></tr></thead><tbody>${metricRows}</tbody></table></div>
  <p class="note">رتبه‌ی قبولی تقریبی این رشته: <b class="num">${fa(m.cutoff_rank)}</b> (عددی تقریبی، نه رتبه‌ی هر دانشگاه).</p>
  ${jobsSec}
  ${uniSec}
  ${subjSec}
  ${prof}`;
}
function compareHtml() {
  const ms = S.compare.map(id => ({ m: byId(id), r: S.results && S.results.ranked.find(x => x.major_id === id) })).filter(x => x.m && x.r);
  const row = (label, f) => `<tr><th scope="row">${label}</th>${ms.map(x => `<td>${f(x)}</td>`).join('')}</tr>`;
  const metricRows = METRICS.map(([k, label]) => row(esc(label), x => x.m.metrics[k] ? `<b class="num">${fmt(x.m.metrics[k].value)}</b> ${confPill(x.m.metrics[k].confidence)}` : '<span class="src">داده‌ی تأییدشده نداریم</span>')).join('');
  return `<h2 id="sheetTitle">مقایسه‌ی رشته‌ها</h2>${S.results && S.results.demo ? '<p class="lead" style="color:var(--risk)">داده‌ها آزمایشی و ساختگی‌اند.</p>' : ''}
  <div class="tbl-wrap" style="margin-top:16px"><table><thead><tr><th></th>${ms.map(x => `<th scope="col" style="color:var(--ink);font-size:1rem">${esc(x.m.name_fa)}</th>`).join('')}</tr></thead><tbody>
  ${row('جایگاه', x => `<b class="num">${fa(x.r.position)}</b>`)}
  ${S.noRank ? '' : row('وضعیت رتبه', x => x.r.reachable ? '<span class="pill safe">دست‌یافتنی</span>' : '<span class="pill dream">دور از رتبه‌ات</span>')}
  ${row('اطمینان کلی', x => confPill(x.r.confidence))}
  ${metricRows}
  ${row('رتبه‌ی قبولی تقریبی', x => `<span class="num">${fa(x.m.cutoff_rank)}</span>`)}
  ${row('کد هالند', x => esc(x.m.holland_code))}
  </tbody></table></div>`;
}

/* ============ رفتارها ============ */
function toast(msg) { const t = $('#toast'); t.textContent = msg; t.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => { t.hidden = true; }, 2600); }
function paintTray() {
  const tray = $('#tray'); tray.hidden = !S.compare.length; document.body.classList.toggle('has-tray', !!S.compare.length);
  $('#trayTags').innerHTML = S.compare.map(id => `<span class="tag">${esc(byId(id) ? byId(id).name_fa : id)}</span>`).join('');
  $('#cmpGo').disabled = S.compare.length < 2;
}
function afterTest() { S.step = 1; render(); }
function pick(i) {
  const g = groups()[S.qi]; if (!g || !g.items[i]) return;
  S.choices[g.id] = g.items[i].id; save(); refreshProfile(); render();
  clearTimeout(S.timer);
  S.timer = setTimeout(() => { if (S.step !== 0) return; if (S.qi < groups().length - 1) { S.qi++; render(); } else { afterTest(); } }, 260);
}
async function loadMajors() {
  const r = await api('/api/majors?market=' + S.market);
  S.majors = r.majors;
}
async function compute() {
  const rankNum = S.rank ? Number(S.rank) : null;
  S.noRank = !rankNum; S.results = null; S.error = ''; S.step = 5; render();
  try {
    S.results = await api('/api/recommend', {
      weights: S.weights, riasec: testDone() && S.profile ? S.profile : null,
      subjects: subjectsDone() ? Object.fromEntries(S.quiz.areas.map(a => [a.id, S.subjects[a.id] / 4])) : null,
      rank: rankNum || 1, market: S.market, wants_challenge: !!S.challenge
    });
  } catch (e) { S.error = e.message; }
  S.filter = 'all'; render();
  $('#app').scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
}
const themeBtn = $('#themeBtn'), mq = matchMedia('(prefers-color-scheme: dark)');
const SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
const MOON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 13.2A8.5 8.5 0 1 1 10.8 3a6.8 6.8 0 0 0 10.2 10.2Z"/></svg>';
const curTheme = () => document.documentElement.dataset.theme || (mq.matches ? 'dark' : 'light');
function paintTheme() { const d = curTheme() === 'dark'; themeBtn.innerHTML = d ? SUN : MOON; themeBtn.setAttribute('aria-label', d ? 'رفتن به تم روشن' : 'رفتن به تم تیره'); }
try { const th = localStorage.getItem(KEY + '-theme'); if (th) document.documentElement.dataset.theme = th; } catch (e) { /* ignore */ }

document.addEventListener('click', async e => {
  const el = e.target.closest('[data-act]'); if (!el) return;
  const a = el.dataset.act;
  if (a === 'pick') pick(Number(el.dataset.i));
  else if (a === 'next') { if (S.qi < groups().length - 1) { S.qi++; render(); } else afterTest(); }
  else if (a === 'back') { clearTimeout(S.timer); if (S.step === 0 && S.qi > 0) S.qi--; else if (S.step === 1) { S.step = 0; S.qi = Math.max(0, groups().length - 1); } else if (S.step >= 2) S.step -= 1; render(); }
  else if (a === 'step') { clearTimeout(S.timer); if (S.step === 4) stopCamera(); S.step = Number(el.dataset.i); render(); }
  else if (a === 'skiptest') { clearTimeout(S.timer); S.step = 1; render(); }
  else if (a === 'market') { S.market = el.dataset.k; save(); try { await loadMajors(); } catch (x) { toast('بارگذاری رشته‌ها انجام نشد.'); } render(); }
  else if (a === 'challenge') { S.challenge = el.dataset.k === 'yes'; save(); render(); }
  else if (a === 'srate') {
    S.subjects[el.dataset.id] = Number(el.dataset.v); save();
    el.parentElement.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === el)));
    const next = $('#subjNext'); if (next) next.disabled = !subjectsDone();
  }
  else if (a === 'subjnext') { S.step = 2; render(); }
  else if (a === 'skipsubj') { S.step = 2; render(); }
  else if (a === 'toRank') { S.step = 3; render(); }
  else if (a === 'skiprank') { S.rank = ''; save(); S.step = 4; render(); }
  else if (a === 'go') {
    const raw = en($('#rank').value);
    if (raw && (!/^\d+$/.test(raw) || Number(raw) < 1 || Number(raw) > 500000)) { $('#rankErr').textContent = 'رتبه را به‌صورت عدد بین ۱ و ۵۰۰٬۰۰۰ وارد کن.'; return; }
    S.rank = raw; save(); S.step = 4; render();
  }
  else if (a === 'vrec_start') startCameraAndRecord();
  else if (a === 'vrec_stop') stopRecording();
  else if (a === 'vanalyze') analyzeRecordedVideo();
  else if (a === 'vback') { stopCamera(); S.step = 3; render(); }
  else if (a === 'vskip') { stopCamera(); compute(); }
  else if (a === 'vnext') { stopCamera(); compute(); }
  else if (a === 'filter') { S.filter = el.dataset.k; render(); }
  else if (a === 'detail') { openSheet(detailHtml(el.dataset.id)); overlay(el.dataset.id); }
  else if (a === 'cmp') {
    const id = el.dataset.id, i = S.compare.indexOf(id);
    if (i >= 0) S.compare.splice(i, 1); else if (S.compare.length >= 3) { toast('حداکثر سه رشته را می‌شود مقایسه کرد.'); return; } else S.compare.push(id);
    paintTray(); render();
  }
  else if (a === 'cmppicks') { S.compare = el.dataset.ids.split(',').slice(0, 3); paintTray(); render(); openSheet(compareHtml(), true); }
  else if (a === 'comparenow') openSheet(compareHtml(), true);
  else if (a === 'clearcmp') { S.compare = []; paintTray(); render(); }
  else if (a === 'close') closeSheet();
  else if (a === 'restart') { stopCamera(); S.choices = {}; S.subjects = {}; S.rank = ''; S.qi = 0; S.step = 0; S.results = null; S.weights = null; S.profile = null; S.challenge = null; S.compare = []; resetVideo(); save(); paintTray(); updateRadar(); render(); }
  else if (a === 'theme') { const n = curTheme() === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = n; try { localStorage.setItem(KEY + '-theme', n); } catch (x) { /* ignore */ } paintTheme(); }
});
document.addEventListener('input', e => { const el = e.target.closest('input[type="range"][data-key]'); if (el) onSlider(el); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeSheet();
  if (e.key === 'Enter' && e.target.id === 'rank') { e.preventDefault(); document.querySelector('[data-act="go"]').click(); }
  if (S.step === 0 && /^[1-6]$/.test(e.key) && !e.target.closest('input,select,textarea') && $('#ov').hidden) { const n = Number(e.key) - 1; if (S.test && n < 6) pick(n); }
});
document.addEventListener('change', e => {
  if (e.target.id === 'vconsent') { S.videoConsent = e.target.checked; render(); }
  else if (e.target.id === 'vfile' && e.target.files && e.target.files[0]) {
    const f = e.target.files[0];
    if (S.videoUrl) URL.revokeObjectURL(S.videoUrl);
    setVideoBlob(f); render();
  }
});
document.addEventListener('click', e => {
  if (e.target.closest('[data-act="vcopy"]') && S.videoResult && navigator.clipboard) {
    navigator.clipboard.writeText(S.videoResult.transcript || '').then(() => toast('متن کپی شد.'), () => toast('کپی نشد.'));
  }
});
addEventListener('pagehide', stopCamera);
$('#stage').addEventListener('mouseover', e => { const c = e.target.closest('.mj'); if (c) overlay(c.dataset.id); });
$('#stage').addEventListener('mouseleave', () => overlay(null));
$('#stage').addEventListener('focusin', e => { const c = e.target.closest('.mj'); if (c) overlay(c.dataset.id); });
$('#stage').addEventListener('focusout', () => overlay(null));

/* ============ شروع ============ */
buildRadar(); paintTheme(); if (mq.addEventListener) mq.addEventListener('change', paintTheme);
(async () => {
  try {
    const [status, test, quiz] = await Promise.all([api('/api/status'), api('/api/interest-test'), api('/api/subject-quiz')]);
    S.status = status; S.test = test; S.quiz = quiz;
    if (status.demo) { const b = $('#demoBanner'); b.textContent = status.message; b.hidden = false; }
    if (status.majors > 0) await loadMajors();
  } catch (e) {
    $('#stage').innerHTML = `<div class="empty">اتصال به سرور برقرار نشد. سرور را اجرا کن و صفحه را دوباره باز کن.</div>`;
    return;
  }
  const first = groups().findIndex(g => S.choices[g.id] == null);
  if (first === -1) { S.qi = Math.max(0, groups().length - 1); if (groups().length) S.step = 1; } else S.qi = first;
  if (answeredCount() > 0) refreshProfile();
  render();
})();