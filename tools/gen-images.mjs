// NB08 캐릭터·배경·엠블럼 그림 1회 생성 (Gemini 이미지 API)
// 사용: GEMINI_API_KEY=... node tools/gen-images.mjs [--only id1,id2] [--variants 2] [--dry]
// 키는 GitHub Secret GEMINI_API_KEY로만 받는다. 키를 출력·저장하지 않는다.
// 비용 상한: MAX_IMAGES(기본 60장) 넘으면 멈춤. 2K 1장 약 $0.05(공식 가격표 2026-12 기준) → 60장 약 $3.
import fs from 'node:fs';
import path from 'node:path';

const KEY = process.env.GEMINI_API_KEY;
const MODEL = process.env.IMAGE_MODEL || 'gemini-nano-banana-2.1';
const MAX_IMAGES = +(process.env.MAX_IMAGES || 60);
const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf(n); return i < 0 ? d : args[i + 1]; };
const DRY = args.includes('--dry');
const ONLY = (opt('--only', process.env.ONLY || '') || '').split(',').filter(Boolean);
const VARIANTS = +(opt('--variants', process.env.VARIANTS || '2'));
const SPEC = process.env.SPEC || 'art/prompts.json'; // 사업별 프롬프트 파일(예: art/nb13-babunse.json)
const OUT = path.resolve('art/out');
const spec = JSON.parse(fs.readFileSync(SPEC, 'utf8'));

if (!KEY && !DRY) { console.error('GEMINI_API_KEY 없음'); process.exit(1); }
fs.mkdirSync(OUT, { recursive: true });

// 응답 JSON 어디에 있든 base64 이미지를 찾는다(Interactions API / generateContent 둘 다)
function findImages(o, acc = []) {
  if (!o || typeof o !== 'object') return acc;
  if (Array.isArray(o)) { o.forEach(x => findImages(x, acc)); return acc; }
  const d = o.inlineData || o.inline_data;
  if (d && typeof d.data === 'string') acc.push({ data: d.data, mime: d.mimeType || d.mime_type || 'image/png' });
  else if ((o.type === 'image' || o.type === 'output_image') && typeof o.data === 'string' && o.data.length > 1000) acc.push({ data: o.data, mime: o.mime_type || o.mimeType || 'image/png' });
  for (const k of Object.keys(o)) if (k !== 'inlineData' && k !== 'inline_data') findImages(o[k], acc);
  return acc;
}

async function callInteractions(prompt, ratio, ref) {
  const input = [];
  for (const x of [].concat(ref || [])) input.push({ type: 'image', data: x.data, mime_type: x.mime });
  input.push({ type: 'text', text: prompt });
  const r = await fetch('https://generativelanguage.googleapis.com/v1beta/interactions', {
    method: 'POST',
    headers: { 'x-goog-api-key': KEY, 'Content-Type': 'application/json', 'Api-Revision': '2026-05-20' },
    body: JSON.stringify({ model: MODEL, input, response_format: { type: 'image', aspect_ratio: ratio, image_size: spec.size || '2K' } })
  });
  if (!r.ok) throw new Error('interactions ' + r.status + ' ' + (await r.text()).slice(0, 300));
  return findImages(await r.json());
}
async function callGenerate(prompt, ratio, ref) {
  const parts = [];
  for (const x of [].concat(ref || [])) parts.push({ inline_data: { mime_type: x.mime, data: x.data } });
  parts.push({ text: prompt });
  const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${MODEL}:generateContent`, {
    method: 'POST',
    headers: { 'x-goog-api-key': KEY, 'Content-Type': 'application/json' },
    body: JSON.stringify({ contents: [{ parts }], generationConfig: { responseModalities: ['IMAGE'], imageConfig: { aspectRatio: ratio, imageSize: spec.size || '2K' } } })
  });
  if (!r.ok) throw new Error('generateContent ' + r.status + ' ' + (await r.text()).slice(0, 300));
  return findImages(await r.json());
}
async function gen(prompt, ratio, ref) {
  const tries = [() => callInteractions(prompt, ratio, ref), () => callGenerate(prompt, ratio, ref)];
  if (ref && !spec.strict_ref) tries.push(() => callInteractions(prompt, ratio, null), () => callGenerate(prompt, ratio, null));
  let last;
  for (const t of tries) { try { const im = await t(); if (im.length) return im[0]; last = new Error('이미지 없음'); } catch (e) { last = e; } }
  throw last;
}

const refs = {};
let made = 0;
const log = [];
for (const it of spec.items) {
  if (ONLY.length && !ONLY.includes(it.id)) continue;
  const char = it.char ? spec.characters[it.char] : '';
  const prompt = [it.prompt, char, spec.style, spec.avoid].filter(Boolean).join(' ');
  for (let v = 1; v <= (it.variants || VARIANTS); v++) {
    if (made >= MAX_IMAGES) { console.log('MAX_IMAGES 도달, 멈춤'); break; }
    const file = path.join(OUT, `${it.id}-${v}.png`);
    if (DRY) { console.log('[dry]', it.id, v, it.ratio, prompt.slice(0, 90) + '…'); continue; }
    try {
      const one = (k) => { if (refs[k]) return refs[k]; if (k.startsWith('file:')) { const fp = k.slice(5); return refs[k] = { data: fs.readFileSync(fp).toString('base64'), mime: fp.endsWith('.png') ? 'image/png' : 'image/jpeg' }; } return null; };
      const ref = it.refs ? it.refs.map(one).filter(Boolean) : (it.ref ? one(it.ref) : null);
      const im = await gen(prompt, it.ratio || '9:16', ref);
      fs.writeFileSync(file.replace(/\.png$/, im.mime.includes('jpeg') ? '.jpg' : '.png'), Buffer.from(im.data, 'base64'));
      if (v === 1 && !refs[it.id]) refs[it.id] = im;
      made++; log.push({ id: it.id, v, ok: true }); console.log('ok', it.id, v);
    } catch (e) { log.push({ id: it.id, v, ok: false, err: String(e.message).slice(0, 200) }); console.log('fail', it.id, v, String(e.message).slice(0, 200)); }
  }
}
fs.writeFileSync(path.join(OUT, 'log.json'), JSON.stringify({ model: MODEL, made, at: new Date().toISOString(), log }, null, 1));
console.log('생성', made, '장');
if (!DRY && made === 0) process.exit(1);
