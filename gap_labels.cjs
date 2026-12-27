"use strict";
// Virtual notices only. The renderer and task effects are inert.
const assert=require("node:assert/strict");
assert.equal(process.versions.node.split(".")[0],"24");
const key="Audio cut out. Use the buttons for this question.",labels=["\u521a\u624d\u65ad\u97f3\u4e86\uff0c\u672c\u6b21\u8bf7\u7528\u6309\u94ae\u9009\u62e9\u3002", "\u525b\u624d\u8072\u97f3\u4e2d\u65b7\uff0c\u9019\u6b21\u8acb\u7528\u6309\u9215\u9078\u64c7\u3002", "\uc18c\ub9ac\uac00 \ub04a\uacbc\uc2b5\ub2c8\ub2e4. \uc774\ubc88\uc5d0\ub294 \ubc84\ud2bc\uc744 \uc0ac\uc6a9\ud558\uc138\uc694.", "Audio cut out. Use the buttons for this question."];
function view(data){
  const handlers={},ui={waiting:{},how:{textContent:"scroll"},
      details:{clientHeight:100,scrollHeight:130,scrollTop:0},wave:{hidden:!data.spoken},allow:{disabled:true}};
  const get=k=>ui[k];
  let reads=0,edits=0;
  const ipcRenderer={
    on(k,fn){handlers[k]=fn;},
    send(k){assert.equal(k,"opensky:read");reads++;}
  };
  ipcRenderer.on("review-status", (_, text) => {
if (typeof text === "string") get("waiting").textContent = text;
});
let manual;
ipcRenderer.on("review-manual", (_, text) => {
if (typeof text !== "string" || !text) return;
manual = text;
get("wave").hidden = true;
if (!get("allow").disabled) get("how").textContent = manual;
});
  const text = get("details");
const read = () => {
if (text.scrollHeight - text.clientHeight - text.scrollTop > 2) return;
text.onscroll = null;
get("allow").disabled = false;
get("how").textContent = manual || data.how || "";
ipcRenderer.send("opensky:read");
};
  function end(){ui.details.scrollTop=30;read();}
  function send(_,k,s){
    assert.equal(typeof s,"string");assert(Object.hasOwn(handlers,k));
    if(k==="review-manual")edits++;
    handlers[k](null,s);
  }
  read();
  return {end,send,ui,get reads(){return reads;},get edits(){return edits;}};
}
function simulate(candidate,s,language,hand,keys,prior,read,lost){
  const tr=(k,p)=>k===key?labels[language]:k.replace("{keys}",p?.keys||"");
  const voice=true,click=null,title="",details="",no="No";
  function describe(){
    const keys=arguments[0]?"KEY":"";
    const spoken = voice && !hand;
const how = hand
? keys
? tr("Click Allow or press {keys}. Voice can\u2019t approve this.", { keys })
: tr("Click Allow to continue. Voice can\u2019t approve this.")
: spoken
? tr("Say \u201cAllow\u201d or \u201c{no}\u201d", { no })
: keys && tr("{keys} allows. Esc cancels.", { keys });
return { title, details, no, yes: tr("Allow"), how, spoken, click };
  }
  let words=describe(keys),scrollPrompt=false;
  const pane=view(words);
  if(read)pane.end();
  let panel={webContents:{},isDestroyed:()=>false},pending=panel;
  const signal={aborted:false},available=()=>true;
  const finish=()=>assert.fail("unexpected decision");
  const safeSend=pane.send;
  const original =
(fn) =>
(...args) => {
if (pending !== panel) return;
try {
if (signal.aborted || !available()) return finish(false);
return fn(...args);
} catch {
finish(false);
}
};
  let trap=false;
  const guarded=fn=>original((...a)=>{try{return fn(...a)}catch(e){trap=true;throw e}});
  const {manualOnly,status}=candidate?makeB():makeA();
  function makeA(){let unclear=0,startedAfterRead=false;
    const manualOnly = () => {
if (!words.spoken || pending !== panel || panel.isDestroyed()) return;
words = { ...words, spoken: false, how: tr("Choose by hand") };
safeSend(panel.webContents, "review-manual", words.how);
};
const status = guarded((state) => {
if (pending !== panel || panel.isDestroyed() || signal.aborted) return;
if (state === "busy") manualOnly();
if (state === "reading") startedAfterRead = read && words.spoken;
if (state === "failed" && words.spoken) state = "repeat";
if (state === "repeat" && startedAfterRead && words.spoken) {
startedAfterRead = false;
if (++unclear === 2) manualOnly();
}
scrollPrompt = !read && (state === "repeat" || state === "ready");
let message;
if (state === "failed") message = tr("Voice unavailable. Use buttons.");
else if (state === "reading") message = tr("Recognizing locally\u2026");
else if (scrollPrompt) message = tr("Scroll to the end first");
else if (!words.spoken) message = tr("Choose by hand");
else if (state === "quiet") message = tr("Pause, then answer");
else if (state === "ready") message = tr("Waiting for you");
else message = tr("Didn\u2019t catch that. Try again?");
safeSend(panel.webContents, "review-status", message);
});
    return {manualOnly,status};
  }
  function makeB(){let unclear=0,startedAfterRead=false;
    const manualOnly = (cut = false) => {
if ((!words.spoken && !cut) || pending !== panel || panel.isDestroyed()) return;
const how = cut ? tr("Audio cut out. Use the buttons for this question.") : tr("Choose by hand");
words = { ...words, spoken: false, how };
safeSend(panel.webContents, "review-manual", words.how);
};
const status = guarded((state) => {
if (pending !== panel || panel.isDestroyed() || signal.aborted) return;
if (state === "cut") manualOnly(true);
if (state === "busy") manualOnly();
if (state === "reading") startedAfterRead = read && words.spoken;
if (state === "failed" && words.spoken) state = "repeat";
if (state === "repeat" && startedAfterRead && words.spoken) {
startedAfterRead = false;
if (++unclear === 2) manualOnly();
}
scrollPrompt = !read && (state === "repeat" || state === "ready");
let message;
if (state === "failed") message = tr("Voice unavailable. Use buttons.");
else if (state === "reading") message = tr("Recognizing locally\u2026");
else if (scrollPrompt) message = tr("Scroll to the end first");
else if (!words.spoken) message = tr("Choose by hand");
else if (state === "quiet") message = tr("Pause, then answer");
else if (state === "ready") message = tr("Waiting for you");
else message = tr("Didn\u2019t catch that. Try again?");
safeSend(panel.webContents, "review-status", message);
});
    return {manualOnly,status};
  }
  const performance={now:()=>999};
  const gapA=({gap() {
if (this.controller.signal.aborted) return;
const cut = this.speech.active || this.speech.loud || this.inFlight;
if (cut) this.lastCutAt = performance.now();
this.utterance++;
this.eligible = false;
this.speech.reset();
this.quiet = 0;
this.waited = 0;
if (cut && !this.overloaded) {
this.overloaded = true;
this.status?.("busy");
}
}}).gap,gapB=({gap() {
if (this.controller.signal.aborted) return;
const cut = this.speech.active || this.speech.loud || this.inFlight;
if (cut) this.lastCutAt = performance.now();
this.utterance++;
this.eligible = false;
this.speech.reset();
this.quiet = 0;
this.waited = 0;
if (cut && !this.cutHintSent) {
this.cutHintSent = true;
this.status?.("cut");
}
if (cut && !this.overloaded) {
this.overloaded = true;
this.status?.("busy");
}
}}).gap;
  const speech={active:false,loud:0,reset(){this.active=false;this.loud=0;}};
  const heard={speech,inFlight:0,controller:{signal:{aborted:false}},utterance:0,
     overloaded:prior,status,gap:candidate?gapB:gapA};
  if(prior)status("busy");
  if(lost)pending=null;
  const seed=pane.edits;
  function cut(){
    speech.loud=s===1?1:0;speech.active=s===2;heard.inFlight=s===3?1:0;
    heard.gap();
  }
  cut();cut();
  assert(!trap);
  if(!read){
    assert(pane.ui.allow.disabled&&pane.ui.how.textContent==="scroll"&&pane.reads===0);
    pane.end();
  }
  assert(!pane.ui.allow.disabled&&pane.reads===1);
  const now=pane.ui.how.textContent;
  if(lost||!s)assert.equal(pane.edits,seed);
  if(!lost&&s)assert(!words.spoken&&pane.ui.wave.hidden);
  return [now.includes("KEY"),now===labels[language],pane.edits-seed];
}
function count(mode){
  let n=0,late=0,correct=0,quiet=0,foreign=0,zh=0,readLater=0,duplicate=0;
  for(let s=0;s<4;s++)for(let language=0;language<4;language++)
    for(let i=0;i<16;i++){
      const hand=!!(i&1),keys=!!(i&2),prior=!!(i&4),read=!!(i&8);
      const params=[mode,s,language,hand,keys,prior,read];
      const [stale,hint,edits]=simulate(...params,false);
      const [,,changes]=simulate(...params,true);
      n++;foreign+=changes;
      if(!s){if(keys&&hand)assert(stale);quiet+=+(!hint&&!edits);continue;}
      if(keys&&hand&&stale)late++;
      if(hint&&edits===1){
        correct++;if(!language)zh++;if(!read)readLater++;
      }
      if(edits>1)duplicate++;
    }
  return {n,late,correct,quiet,foreign,zh,readLater,duplicate};
}
process.stdout.write(JSON.stringify([count(false),count(true)]));
