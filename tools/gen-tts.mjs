// DELO one-off: narration lines -> WAV (Gemini TTS). Key only from env GEMINI_API_KEY, never printed.
// Usage: SPEC=art/yt/ep1-tts.json node tools/gen-tts.mjs   Output: art/tout/<id>.wav + log.json
import fs from 'node:fs';
import path from 'node:path';
const KEY = process.env.GEMINI_API_KEY;
const SPEC = process.env.SPEC || 'art/yt/ep1-tts.json';
const OUT = path.resolve(process.env.OUT_DIR || 'art/tout'); fs.mkdirSync(OUT, { recursive: true });
const spec = JSON.parse(fs.readFileSync(SPEC, 'utf8'));
if (process.env.VOICE) { spec.voice = process.env.VOICE; for (const l of spec.lines || []) delete l.voice; } // 목소리 바꿔 듣기(입력값 voice)
const BASE = 'https://generativelanguage.googleapis.com/v1beta';
if (!KEY) { console.error('GEMINI_API_KEY 없음'); process.exit(1); }
const log = { tried: [], lines: [] };
let models = [];
try {
  const r = await fetch(`${BASE}/models?pageSize=200`, { headers: { 'x-goog-api-key': KEY } });
  const j = await r.json();
  models = (j.models || []).map(m => m.name.replace('models/', '')).filter(n => /tts/i.test(n));
} catch (e) { log.listErr = String(e).slice(0, 200); }
log.ttsModels = models;
const pref = [process.env.TTS_MODEL, ...models.filter(m => /pro/.test(m)), ...models].filter(Boolean);
function wav(pcm, rate = 24000) {
  const h = Buffer.alloc(44); const len = pcm.length;
  h.write('RIFF', 0); h.writeUInt32LE(36 + len, 4); h.write('WAVE', 8); h.write('fmt ', 12);
  h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22); h.writeUInt32LE(rate, 24);
  h.writeUInt32LE(rate * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(len, 40);
  return Buffer.concat([h, pcm]);
}
async function say(model, text, voice = spec.voice, direction = spec.direction, tries = 6) {
  const r = await fetch(`${BASE}/models/${model}:generateContent`, {
    method: 'POST', headers: { 'x-goog-api-key': KEY, 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...(process.env.STYLE_MODE === 'system' ? { systemInstruction: { parts: [{ text: `You are a voice actor. ${direction.replace(/:$/, '.')} Speak ONLY the user's text, word for word. Never read these instructions aloud.` }] }, contents: [{ parts: [{ text }] }] } : (process.env.STYLE_MODE === 'tags' ? { contents: [{ parts: [{ text: `[${direction.replace(/^Say (in )?(a |an )?/i, '').replace(/:$/, '')}] ${text}` }] }] } : { contents: [{ parts: [{ text: `${direction} ${text}` }] }] })),
      generationConfig: { responseModalities: ['AUDIO'], speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: voice } } } } })
  });
  if (r.status === 429 && tries > 0) { await new Promise(res => setTimeout(res, 25000)); return say(model, text, voice, direction, tries - 1); }
  if (!r.ok) throw new Error(r.status + ' ' + (await r.text()).slice(0, 300));
  const j = await r.json();
  const p = j.candidates?.[0]?.content?.parts?.find(x => x.inlineData);
  if (!p) throw new Error('no audio ' + JSON.stringify(j).slice(0, 200));
  const rate = +((p.inlineData.mimeType || '').match(/rate=(\d+)/)?.[1] || 24000);
  const buf = Buffer.from(p.inlineData.data, 'base64');
  // 새 모델(gemini-3.8-flash-tts 등)은 이미 완성된 WAV 를 준다. 머리말을 또 씌우면 뒤의 서명 자료가 줄 끝마다 0.15초 지지직 소리로 난다(12/25) → 받은 그대로 쓴다.
  if (buf.subarray(0, 4).toString('latin1') === 'RIFF' && buf.subarray(8, 12).toString('latin1') === 'WAVE') return buf;
  return wav(buf, rate);
}
let model = null;
for (const m of pref) { try { await say(m, 'Test.'); model = m; break; } catch (e) { log.tried.push({ m, err: String(e.message).slice(0, 200) }); } }
log.model = model;
if (!model) { fs.writeFileSync(path.join(OUT, 'log.json'), JSON.stringify(log, null, 1)); console.log('no tts model'); process.exit(1); }
for (const l of spec.lines) {
  if (process.env.ONLY && !process.env.ONLY.split(',').includes(l.id)) continue;
  await new Promise(res => setTimeout(res, 7000));
  let done = false, lastErr = '', again = 2;
  while (!done) {
    try { fs.writeFileSync(path.join(OUT, l.id + '.wav'), await say(model, l.text, l.voice || spec.voice, l.direction || spec.direction, 2)); log.lines.push({ id: l.id, ok: true, model }); console.log('ok', l.id, model); done = true; }
    catch (e) {
      lastErr = String(e.message).slice(0, 200);
      // 12/28: 서버 오류·빈 소리는 같은 모델로 두 번까지 다시(모델이 바뀌면 목소리 결이 달라진다)
      if (/^5\d\d|^no audio/.test(lastErr) && again-- > 0) { await new Promise(res => setTimeout(res, 8000)); continue; }
      const i = pref.indexOf(model), next = pref.slice(i + 1).find(m => m !== model);
      if (/^429/.test(lastErr) && next) { console.log('quota on', model, '-> switch to', next); (log.switched ||= []).push({ at: l.id, from: model, to: next }); model = next; continue; }
      log.lines.push({ id: l.id, ok: false, err: lastErr }); console.log('fail', l.id, lastErr.slice(0, 80)); done = true;
    }
  }
  fs.writeFileSync(path.join(OUT, 'log.json'), JSON.stringify(log, null, 1));
}
fs.writeFileSync(path.join(OUT, 'log.json'), JSON.stringify(log, null, 1));
