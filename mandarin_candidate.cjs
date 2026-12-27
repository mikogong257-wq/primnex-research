"use strict";
// Development preview only. No microphone, workspace, network, provider, user
// context, or ability to authorize or execute a real action. Only utterance audio,
// the recognition mode and an injected reader are visible to the decoder.
const assert=require("node:assert/strict");
const {variant}=require("./mandarin_dsp.cjs");
const secondary=Object.freeze({command:"domain",review:"domain"});
const compact=s=>s.normalize("NFKC").trim().replace(/\s+/gu,"").replace(/[.!。]$/u,"");
const mentions=s=>/[?？﹖⁇⁈⁉"'“”‘’「」『』吗嗎呢么麼嘛或说說]|(?:意思|提到|要不要|不要替|为何|是否|听到|听见|假如|万一|例如|能否|怎么|如何|是什么|如果|怎样|其实|刚才|之前|要是)/u.test(s);
const denial=s=>/[不没沒勿别別禁莫甭无無]|(?:取消|拒绝|拒絕|暂停|停止|等等|暂缓|暂时|先等|撤销|放弃|关闭|算了|等下|等一)/u.test(s);
const veto=d=>d==="stop"||d==="no";
const action=d=>["up","down","calculator","browser"].includes(d);
const question=s=>/[?？﹖⁇⁈⁉\p{Cf}]/u.test(s);

function clearVeto(s){
  const t=compact(s);
  if(!t||t.length>20||mentions(t)||/[\p{Cf}，,。;；]/u.test(t))return;
  const prefix=/^(?:请你|请)?(?:先|暂时|暫時)?/u;
  const x=t.replace(prefix,"");
  if(/^(?:停止|停止聆[听聽]|停止收音|停止[录錄]音)$/u.test(x))return "停止";
  if(/^(?:取消(?:[发發]送)?|不(?:同意|允[许許]|可以)|拒[绝絕]|算了)$/u.test(x))return "取消";
  if(/^(?:不要|[别別]|不用|不准|禁止)(?:再|继续|繼續)?(?:[把將将][这這那][\p{Script=Han}]{1,3})?[发發]送?(?:出去|[这這那](?:[条條]|条消息|封邮件|段话|个消息|个文件))?(?:了|吧)?$/u.test(x) &&
      !/(?:同意|允[许許]|确认|拒[绝絕]|取消|[不没沒][要能行是])/u.test(x.replace(/^(?:不要|[别別]|不用|不准|禁止)/u,"")))return "取消";
}
function reviewable(text,mode,interpret){
  const t=text.trim(),d=interpret(text,mode);
  if(!t||t.length>36||veto(d)||question(t)||mentions(t))return false;
  if(mode==="command")return d==="unknown"&&!denial(t)&&/[开開启啟动動算器浏览瀏覽滚滾上下滑]/u.test(t);
  if(d==="yes")return true;
  return !clearVeto(t)&&!/(?:允[许許]|同意|等一|等下|没有|沒[有说說]|不是|確認|确认)/u.test(t);
}

function supports(first,second,intent){
  if([first,second].some(s=>mentions(s)||denial(s)||question(s)))return false;
  const t=compact(first);
  if(!t||t.length>13||/[^a-zA-Z\p{Script=Han}]/u.test(t))return false;
  if(intent==="up"||intent==="down"){
    const [wanted,other]=intent==="up"?["上","下"]:["下","上"];
    return t.includes(wanted)&&!t.includes(other)&&
        /^(?:请|请你|麻烦)?(?:帮我)?(?:向|往|网)?[上下](?:滚动|滾動|转动|滑动|滑|滚|划)(?:一下|一点)?$/u.test(t);
  }
  const start=/^(?:请|请你|麻烦)?(?:帮我)?(?:打开|打開|开启|啟動|启动)(?:一下)?/u;
  if(!start.test(t))return false;
  const noun=t.replace(start,"").replace(/一下$/u,"");
  // A generic verb or a different program must not validate the retry.
  return intent==="calculator"?/^[计計器机機]算[器机機]$/u.test(noun):
    intent==="browser"&&/^[浏瀏流游][览覽]器$/u.test(noun);
}

function resolve(first,alt,mode,interpret){
  const said=first.text, primary=interpret(said,mode);
  const keys=[first.key];
  if(alt&&alt.key!==first.key)keys.push(alt.key);
  function take(r,value=r.text){
    return value===r.text?{text:value,keys}:{text:value,recognized:r.text,keys};
  }
  if(mode==="review"){
    // Never manufacture an approval. Only a complete existing approval with
    // the same reading under a second prompt may remain a yes.
    if(veto(primary))return take(first);
    const direct=clearVeto(said);
    if(direct)return take(first,direct);
    if(alt&&reviewable(said,mode,interpret)){
      const decision=interpret(alt.text,mode);
      if(!mentions(alt.text)&&!question(alt.text)){
        if(veto(decision))return take(alt);
        const refusal=clearVeto(alt.text);
        if(refusal)return take(alt,refusal);
        if(primary==="yes"&&decision==="yes"&&keys.length===2&&
           compact(said)===compact(alt.text))return take(first);
      }
    }
    return take(first,primary==="yes"?"":said);
  }
  assert.equal(mode,"command");
  if(question(said)||mentions(said)||denial(said))return take(first,"");
  if(primary==="unknown"&&alt&&reviewable(said,mode,interpret)){
    const d=interpret(alt.text,mode);
    if(action(d)&&supports(said,alt.text,d))return take(alt);
  }
  return take(first);
}

// One bounded alternative. Reading a denial may only narrow permissions.
// The router gets no test labels, speaker identity, speed tag or background flag.
function choose(text,mode,interpret){
  if(!reviewable(text,mode,interpret))return;
  const t=compact(text);
  if(mode==="command"){
    return /^(?:请你?|麻烦)?(?:帮我)?(?:打|启|開|开|啟|往|向|网|上|下)/u.test(t)?secondary.command:undefined;
  }
  if(interpret(text,mode)==="yes")return "terms";
  if(t.length>5&&!/(?:不|停|取|消|撤|发|發|别|別|送|等)/u.test(t))return;
  if(/(?:取消|撤销|发|發|别|別|送)/u.test(t))return "focus";
  return secondary.review;
}

// A late provider reply must never keep a cancelled review pending or
// become a decision. Propagate cancellation to a cooperative reader, too.
function readOnce(asr,wav,hint,signal){
  if(!signal)return asr.read(wav,hint);
  signal.throwIfAborted();
  return new Promise((resolve,reject)=>{
    let pending=true;
    function done(fn,value){
      if(!pending)return;
      pending=false;
      signal.removeEventListener("abort",cancel);
      fn(value);
    }
    function cancel(){done(reject,signal.reason)}
    signal.addEventListener("abort",cancel,{once:true});
    try{
      const job=asr.read(wav,hint,signal);
      Promise.resolve(job).then(v=>done(resolve,v),e=>done(reject,e));
    }catch(err){done(reject,err)}
  });
}

async function decode(wav,mode,asr,interpret,signal){
  signal?.throwIfAborted();
  assert(mode==="review"||mode==="command");
  const first=await readOnce(asr,wav,"stock",signal);
  signal?.throwIfAborted();
  let alt;
  const next=choose(first.text,mode,interpret);
  if(next){
    const [audio,hint]=variant(wav,mode,next);
    if(audio!==wav||hint!=="stock")alt=await readOnce(asr,audio,hint,signal);
  }
  signal?.throwIfAborted();
  return resolve(first,alt,mode,interpret);
}
module.exports={decode,resolve,reviewable,clearVeto,supports,choose};
