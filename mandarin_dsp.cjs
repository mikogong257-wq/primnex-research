"use strict";
// Offline proposals. The only inputs are a complete mono utterance and a fixed
// recognition purpose. There is no file, fixture ID, network or device access.
const assert = require("node:assert/strict");
const prefix="data:audio/wav;base64,";
const stride=160; // 10 ms at 16 kHz
function pcm(wav) {
  assert(typeof wav==="string" && wav.startsWith(prefix) && wav.length<=1500000);
  const bytes=Buffer.from(wav.slice(prefix.length),"base64");
  assert(bytes.length>44 && bytes.length<=44+32*32000);
  assert(bytes.toString("ascii",0,4)==="RIFF" && bytes.toString("ascii",8,16)==="WAVEfmt ");
  assert.equal(bytes.readUInt32LE(4),bytes.length-8);
  assert.equal(bytes.readUInt32LE(16),16);
  assert.equal(bytes.readUInt16LE(20),1);
  assert.equal(bytes.readUInt16LE(22),1);
  assert.equal(bytes.readUInt32LE(24),16000);
  assert.equal(bytes.readUInt32LE(28),32000);
  assert.equal(bytes.readUInt16LE(32),2);
  assert.equal(bytes.readUInt16LE(34),16);
  assert.equal(bytes.toString("ascii",36,40),"data");
  assert.equal(bytes.readUInt32LE(40),bytes.length-44);
  assert.equal((bytes.length-44)%(stride*2),0);
  const x=new Int16Array((bytes.length-44)/2);
  for(let i=0;i<x.length;i++)x[i]=bytes.readInt16LE(44+2*i);
  return {x,header:bytes.subarray(0,44)};
}
function encode(header,values) {
  const bytes=Buffer.alloc(44+values.length*2);
  header.copy(bytes);
  bytes.writeUInt32LE(bytes.length-8,4);
  bytes.writeUInt32LE(bytes.length-44,40);
  for(let i=0;i<values.length;i++)
    bytes.writeInt16LE(Math.max(-32768,Math.min(32767,Math.round(values[i]))),44+i*2);
  return prefix+bytes.toString("base64");
}
function rms(x) {
  const a=[];
  for(let start=0;start<x.length;start+=stride){
    let sum=0;
    for(let k=start;k<start+stride;k++)sum+=x[k]*x[k];
    a.push(Math.sqrt(sum/stride));
  }
  return a;
}
function focus(x) {
  const a=rms(x),n=a.length;
  // Leave onsets, low-energy consonants and overall duration intact. Soften
  // the background with a look-ahead envelope, never splice two utterances.
  const sorted=a.filter(z=>z>=180).sort((a,b)=>a-b);
  if(sorted.length<10)return x;
  const peak=sorted[Math.floor(.91*sorted.length)];
  const curve=a.map((v,k)=>{
    let db=v;
    for(let j=Math.max(0,k-7);j<Math.min(n,k+9);j++){
      db=Math.max(db,a[j]*Math.exp(-Math.abs(k-j)/6));
    }
    const t=Math.min(1,Math.max(0,(db/peak-.17)/.44));
    return .105+.895*t*t*(3-2*t);
  });
  const y=new Int16Array(x.length);
  for(let k=0;k<n;k++){
    const before=curve[Math.max(0,k-1)],after=curve[k];
    for(let j=0;j<stride;j++){
      const i=k*stride+j;
      y[i]=Math.round(x[i]*(before+(after-before)*(j+.5)/stride));
    }
  }
  return y;
}
// Waveform similarity overlap-add, expanding short utterances without
// resampling their pitch. Direct anchors bound drift at both ends.
function expand(x){
  const hop=320, overlap=240, step=248;
  if(x.length<1600)return x;
  const total=stride*Math.round(x.length*hop/step/stride);
  const y=new Int16Array(total);
  y.set(x.subarray(0,hop+overlap));
  for(let dest=hop;dest+overlap<total;dest+=hop){
    const width=Math.min(hop+overlap,total-dest);
    const anchor=Math.min(x.length-width,Math.round(dest*step/hop));
    let pos=anchor;
    if(dest+width!==total){
      let best=-Infinity;
      const lo=Math.max(0,anchor-81), hi=Math.min(x.length-width,anchor+81);
      for(let cand=lo;cand<=hi;cand+=2){
        let xy=0,xx=1,yy=1;
        for(let j=1;j<overlap;j+=3){
          const a=y[dest+j],b=x[cand+j];
          xx+=a*a; yy+=b*b; xy+=a*b;
        }
        const score=xy/Math.sqrt(xx*yy)-.022*Math.abs(cand-anchor)/81;
        if(score>best){best=score;pos=cand}
      }
    }else pos=x.length-width;
    for(let j=0;j<overlap;j++){
      const alpha=.5-.5*Math.cos(Math.PI*(j+.5)/overlap);
      y[dest+j]=Math.round(y[dest+j]*(1-alpha)+x[pos+j]*alpha);
    }
    y.set(x.subarray(pos+overlap,pos+width),dest+overlap);
  }
  return y;
}
function transform(wav,method) {
  if(method==="raw")return wav;
  assert(["focus","expand","gentle"].includes(method));
  const {x,header}=pcm(wav);
  if(x.length>16000*7)return wav;
  const y=method==="expand"?x:focus(x);
  return encode(header,method==="focus"?y:expand(y));
}
const variants={
  terms:["raw","vocab"],
  domain:["raw","domain"],
  focus:["focus","stock"],
  expand:["expand","stock"],
  gentle:["gentle","vocab"],
};
function variant(wav,mode,stage){
  assert(Object.hasOwn(variants,stage));
  assert(mode==="review"||mode==="command");
  const [method,hint]=variants[stage];
  if(hint==="domain")return [wav,require("./mandarin_lexicon.cjs").keys[mode]];
  return [transform(wav,method),hint==="vocab"?mode==="review"?"short":"desktop":hint];
}
module.exports={transform,variant,pcm,rms};
