// DELO one-off: turn approved still illustrations into short silent loop videos (Gemini API, Gemini Omni Flash).
// Usage: GEMINI_API_KEY=... node tools/gen-videos.mjs [--dry] [--only=id1,id2] [--spec=art/videos.json]
// Env: MODEL (default from spec), ONLY, SPEC, MAX_VIDEOS (default 10), OUT (default art/vout)
// The key is never printed or written. Every response is logged with base64 data removed (log.json) so a changed
// response shape can be fixed from the log.
import fs from 'node:fs';
import path from 'node:path';

const args = Object.fromEntries(process.argv.slice(2).map(a => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const SPEC = args.spec || process.env.SPEC || 'art/videos.json';
const spec = JSON.parse(fs.readFileSync(SPEC, 'utf8'));
const MODEL = process.env.MODEL || spec.model || 'gemini-omni-1.2-flash';
const OUT = process.env.OUT || 'art/vout';
const MAX = +(process.env.MAX_VIDEOS || 10);
const ONLY = (args.only || process.env.ONLY || '').split(',').map(s => s.trim()).filter(Boolean);
const DRY = !!args.dry;
const KEY = process.env.GEMINI_API_KEY;
const BASE = 'https://generativelanguage.googleapis.com/v1beta';
const PRICE_720 = 0.07; // USD per second at 720p (ai.google.dev pricing, 12/12: 5,792 tok/s x $12/M)

let items = spec.items.filter(i => !ONLY.length || ONLY.includes(i.id));
if (items.length > MAX) { console.log(`capped ${items.length} -> ${MAX}`); items = items.slice(0, MAX); }
const secs = it => parseInt(it.duration || (spec.response_format || {}).duration || '6', 10);
console.log(`model ${MODEL} | ${items.length} videos | est ~$${items.reduce((a, it) => a + secs(it) * (it.resolution === '360p' ? 0.023 : PRICE_720), 0).toFixed(2)}`);
for (const it of items) console.log(' -', it.id, '<-', it.image);
if (DRY) process.exit(0);
if (!KEY) { console.error('GEMINI_API_KEY missing'); process.exit(1); }
fs.mkdirSync(OUT, { recursive: true });

const H = { 'content-type': 'application/json', 'x-goog-api-key': KEY };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const strip = o => JSON.parse(JSON.stringify(o, (k, v) => (k === 'data' && typeof v === 'string' && v.length > 200) ? `<base64 ${v.length}>` : v));

// find video in any response shape: {type:'video', data|uri}, output_video{data|uri}, file names
export function findVideo(o) {
  const hits = [];
  const walk = (x) => {
    if (!x || typeof x !== 'object') return;
    if (Array.isArray(x)) return x.forEach(walk);
    const mt = x.mime_type || x.mimeType || '';
    if ((x.type === 'video' || /^video\//.test(mt)) && (x.data || x.uri || x.file_uri || x.fileUri)) hits.push(x);
    if (x.output_video) hits.push(x.output_video);
    for (const v of Object.values(x)) walk(v);
  };
  walk(o);
  return hits[0] || null;
}

async function api(method, url, body) {
  const r = await fetch(url, { method, headers: H, body: body ? JSON.stringify(body) : undefined });
  const t = await r.text();
  let j; try { j = JSON.parse(t); } catch { j = { raw: t.slice(0, 500) }; }
  if (!r.ok) { const e = new Error(`${r.status} ${(j.error && j.error.message) || t.slice(0, 300)}`); e.body = j; throw e; }
  return j;
}

async function download(v, file) {
  if (v.data) { fs.writeFileSync(file, Buffer.from(v.data, 'base64')); return 'inline'; }
  const uri = v.uri || v.file_uri || v.fileUri;
  const m = /files\/([^/:?]+)/.exec(uri || '');
  if (m) {
    for (let i = 0; i < 60; i++) {
      const f = await api('GET', `${BASE}/files/${m[1]}`);
      if (f.state === 'ACTIVE' || !f.state) break;
      if (f.state === 'FAILED') throw new Error('file FAILED');
      await sleep(5000);
    }
    const r = await fetch(`${BASE}/files/${m[1]}:download?alt=media`, { headers: { 'x-goog-api-key': KEY } });
    if (!r.ok) throw new Error('download ' + r.status);
    fs.writeFileSync(file, Buffer.from(await r.arrayBuffer())); return 'file';
  }
  // 키는 Google API 주소에만 보낸다(다른 주소로 새지 않게)
  const gh = /^https:\/\/([a-z0-9-]+\.)*googleapis\.com\//.test(uri || '');
  const r = await fetch(uri, gh ? { headers: { 'x-goog-api-key': KEY } } : {});
  if (!r.ok) throw new Error('download ' + r.status);
  fs.writeFileSync(file, Buffer.from(await r.arrayBuffer())); return 'uri';
}

const log = [];
let ok = 0;
for (const it of items) {
  const img = fs.readFileSync(it.image).toString('base64');
  const mime = it.image.endsWith('.png') ? 'image/png' : 'image/jpeg';
  // first_only: 첫 장면만 고정(이야기가 움직이는 장면). 기본은 같은 그림을 처음·끝에 둬서 반복 영상.
  const firstOnly = !!(it.first_only || spec.first_only);
  const text = firstOnly
    ? `[# Sources <FIRST_FRAME>@Image1] ${spec.style} ${it.prompt} Avoid: ${spec.avoid}`
    : `[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2] ${spec.style} ${it.prompt} Avoid: ${spec.avoid}`;
  const input = [{ type: 'image', data: img, mime_type: mime }];
  if (!firstOnly) input.push({ type: 'image', data: img, mime_type: mime });
  if (it.audio) input.push({ type: 'audio', data: fs.readFileSync(it.audio).toString('base64'), mime_type: it.audio.endsWith('.mp3') ? 'audio/mpeg' : 'audio/wav' });
  input.push({ type: 'text', text: it.audio ? text.replace('] ', ' <AUDIO>@Audio1] ') : text });
  const rf = Object.assign({ type: 'video', aspect_ratio: '9:16', resolution: '720p', delivery: 'uri' }, spec.response_format || {});
  if (it.duration) rf.duration = it.duration;
  if (it.resolution) rf.resolution = it.resolution;
  const body = { model: MODEL, input, response_format: rf };
  const rec = { id: it.id, model: MODEL, started: new Date().toISOString() };
  try {
    let res = await api('POST', `${BASE}/interactions`, body);
    rec.first = strip(res);
    // long-running: poll the interaction until a video shows up or it fails (max ~12 min)
    let v = findVideo(res);
    for (let i = 0; !v && i < 72; i++) {
      const st = (res.status || res.state || '').toString().toLowerCase();
      if (/fail|error|cancel/.test(st)) throw new Error('interaction ' + st);
      if (!res.id && !res.name) break;
      await sleep(10000);
      res = await api('GET', `${BASE}/interactions/${encodeURIComponent(res.id || String(res.name).split('/').pop())}`);
      v = findVideo(res);
    }
    rec.last = strip(res);
    if (!v) throw new Error('no video in response (see log.json)');
    const file = path.join(OUT, `${it.id}.mp4`);
    rec.via = await download(v, file);
    rec.bytes = fs.statSync(file).size;
    rec.ok = true; ok++;
    console.log('ok', it.id, rec.bytes, 'bytes via', rec.via);
  } catch (e) {
    rec.ok = false; rec.error = e.message; if (e.body) rec.errorBody = strip(e.body);
    console.log('FAIL', it.id, e.message);
  }
  rec.finished = new Date().toISOString();
  log.push(rec);
  fs.writeFileSync(path.join(OUT, 'log.json'), JSON.stringify(log, null, 2));
}
console.log(`done ${ok}/${items.length}`);
if (!ok) process.exit(1);
