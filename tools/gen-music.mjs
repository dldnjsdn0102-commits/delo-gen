// DELO one-off: background music via Gemini API music model (Lyria) if available. Key from env only.
import fs from 'node:fs'; import path from 'node:path';
const KEY = process.env.GEMINI_API_KEY; const BASE = 'https://generativelanguage.googleapis.com/v1beta';
const OUT = path.resolve('art/mout'); fs.mkdirSync(OUT, { recursive: true });
const PROMPT = process.env.PROMPT || '';
const log = {};
const r = await fetch(`${BASE}/models?pageSize=300`, { headers: { 'x-goog-api-key': KEY } });
const all = ((await r.json()).models || []);
log.music = all.filter(m => /lyria|music/i.test(m.name)).map(m => ({ n: m.name, methods: m.supportedGenerationMethods }));
log.audioish = all.filter(m => /audio|native/i.test(m.name)).map(m => m.name);
function findAudio(o, acc = []) { if (!o || typeof o !== 'object') return acc; if (Array.isArray(o)) { o.forEach(x => findAudio(x, acc)); return acc; }
  const d = o.inlineData || o.inline_data; if (d && /audio/.test(d.mimeType || d.mime_type || '')) acc.push(d);
  else if (o.type === 'audio' && typeof o.data === 'string') acc.push({ data: o.data, mimeType: o.mime_type || 'audio/wav' });
  for (const k of Object.keys(o)) findAudio(o[k], acc); return acc; }
log.tries = [];
const names = log.music.map(x => x.n.replace('models/', '')).filter(n => !/realtime/.test(n));
const order = [process.env.MUSIC_MODEL, ...names.filter(n => /3\.5|pro/.test(n)), ...names].filter((v, i, a) => v && a.indexOf(v) === i);
for (const m of order) {
  for (const mode of ['interactions', 'generate']) {
    try {
      const res = mode === 'interactions'
        ? await fetch(`${BASE}/interactions`, { method: 'POST', headers: { 'x-goog-api-key': KEY, 'Content-Type': 'application/json', 'Api-Revision': '2026-05-20' }, body: JSON.stringify({ model: m, input: [{ type: 'text', text: PROMPT }], response_format: { type: 'audio' } }) })
        : await fetch(`${BASE}/models/${m}:generateContent`, { method: 'POST', headers: { 'x-goog-api-key': KEY, 'Content-Type': 'application/json' }, body: JSON.stringify({ contents: [{ parts: [{ text: PROMPT }] }], generationConfig: { responseModalities: ['AUDIO'] } }) });
      const txt = await res.text();
      if (!res.ok) { log.tries.push({ m, mode, st: res.status, e: txt.slice(0, 250) }); continue; }
      const au = findAudio(JSON.parse(txt));
      if (!au.length) { log.tries.push({ m, mode, e: 'no audio ' + txt.replace(/"data":"[^"]{100,}"/g, '"data":"…"').slice(0, 300) }); continue; }
      au.forEach((a, i) => fs.writeFileSync(path.join(OUT, `${m}-${mode}-${i}.${/mp3|mpeg/.test(a.mimeType || a.mime_type) ? 'mp3' : 'wav'}`), Buffer.from(a.data, 'base64')));
      log.tries.push({ m, mode, ok: au.length, mime: au[0].mimeType || au[0].mime_type });
      break;
    } catch (e) { log.tries.push({ m, mode, e: String(e).slice(0, 200) }); }
  }
  if (log.tries.some(t => t.ok)) break;
}
fs.writeFileSync(path.join(OUT, 'log.json'), JSON.stringify(log, null, 1)); console.log(JSON.stringify(log).slice(0, 1500));
