// 공개 유튜브 쇼츠의 첫 몇 초(말·화면·자막)를 글로 옮긴다. ids 는 쉼표로. 결과 intro.json
import fs from 'fs';
const key=process.env.GEMINI_API_KEY,model=process.env.MODEL||'gemini-3.5-flash-lite',ids=process.env.IDS.split(',').filter(Boolean),out={};
const P='이 한국 요리 쇼츠를 끝까지 보고 JSON 하나로만 답해라(코드블록 금지): {"lines":[{"s":시작초,"t":"들리는 말 그대로"}],"first":"0~1초 화면에 보이는 것 한 줄","caption":"맨 처음 크게 뜨는 자막","food":완성된 음식이 처음 보이는 초(없으면 -1),"last":"마지막 말 그대로"}. lines 는 처음 8초 안에 나오는 나레이션을 문장·호흡 단위로 순서대로. 들리지 않는 말은 절대 지어내지 말고, 말이 없으면 빈 배열.';
const S=ms=>new Promise(r=>setTimeout(r,ms));let fail=0;
async function one(id){for(let k=0;k<4;k++){try{const r=await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`,{method:'POST',headers:{'content-type':'application/json','x-goog-api-key':key},body:JSON.stringify({contents:[{parts:[{fileData:{fileUri:'https://www.youtube.com/watch?v='+id}},{text:P}]}],generationConfig:{temperature:0,maxOutputTokens:1500,responseMimeType:'application/json'}})});
 const j=await r.json();if(r.status!==200){if(k===3||r.status===400||r.status===404){out[id]={err:r.status+' '+String(j.error?.message).slice(0,160)};fail++;return}await S(15000);continue}
 out[id]=JSON.parse(j.candidates[0].content.parts.map(x=>x.text||'').join(''));return}catch(e){if(k===3){out[id]={err:String(e).slice(0,100)};fail++}await S(4000)}}}
const q=[...ids];await Promise.all(Array.from({length:6},async()=>{while(q.length)await one(q.shift())}));
fs.writeFileSync('intro.json',JSON.stringify(out));console.log('ok',ids.length-fail,'fail',fail);
