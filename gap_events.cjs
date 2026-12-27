"use strict";
// Controls only. No real IPC, action, audio, text, desktop, module file or service.
const assert=require("node:assert/strict");
const {createHash}=require("node:crypto");
assert.equal(process.versions.node.split(".")[0],"24");
const delays=[0,1,19,20,21,159,160,161,199,200,201,379,380,381,398,399,400,401,419,420,421,599,600,601,799,800,801,1199,1200,1201];
const sequences=[["b"],["k"],["n"],["s"],["f"],["k","k50","k199","k400","k801"],
  ["k","b801"],["b","n1"],["k","s1"],["b","b400"]];
function exercise(mode,stream,delay,scene,seq){
  let tick=5000,result=0;
  const performance={now:()=>tick};
  let manual=false;
  const panel={webContents:{mainFrame:{}}};
  let pending=scene===8?null:panel;
  const signal={aborted:scene===6},available=()=>scene!==7,registered=true;
  const read=scene!==1,settle=400,at=tick+delay;
  const ready=scene===2?0:at-(scene===3?399:scene===9?400:900);
  const expiresAt=scene===4?at:scene===5?at-1:at+20000;
  const onClick=null,onStop=null,onShortcut=null;
  const manualOnly=()=>{manual=true};
  const status=type=>{if(type==="busy")manualOnly()};
  const speech={late:[],discardTranscript(){},discardPartial(){},
    reset() {
this.clear();
for (const { pending } of this.late) pending.controller.abort();
this.late = [];
},
clear() {
this.discardTranscript();
this.discardPartial();
this.held = this.wordless = false;
this.partialBlocks = 0;
this.sound = 0;
this.skipPreviews = false;
this.attempts = 0;
this.parts = [];
this.loud = 0;
this.quiet = 0;
this.active = false;
}
  };
  speech.reset();
  const heard={speech,inFlight:0,controller:{signal:{aborted:false}},
    utterance:0,eligible:true,overloaded:stream===6,status,
    gap:mode?({  gap() {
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
}
}).gap:({  gap() {
if (this.controller.signal.aborted) return;
const cut = this.speech.active || this.speech.loud || this.inFlight;
this.utterance++;
this.eligible = false;
this.speech.reset();
this.quiet = 0;
this.waited = 0;
if (cut && !this.overloaded) {
this.overloaded = true;
this.status?.("busy");
}
}
}).gap
  };
  const voice=mode?{cutAt() { return heard.lastCutAt; },
pendingAnswer() {
return heard.inFlight > 0 || heard.speech.active || heard.speech.loud > 0;
},}:{pendingAnswer() {
return heard.inFlight > 0 || heard.speech.active || heard.speech.loud > 0;
},};
  const guarded =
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
const trusted = (event) =>
event.sender === panel.webContents &&
!!event.senderFrame &&
event.senderFrame === panel.webContents.mainFrame;
const respond = guarded((event, answer) => {
if (!trusted(event)) return;
const accept = answer === true && canConfirmByHand();
onClick?.(accept);
if (answer === "stop") {
finish(false, "stop");
onStop?.();
} else if (answer !== true) finish(false, "no");
else if (accept) finish(true, "allow");
});
  const before=() => {
if (!ready || !read || performance.now() - ready < settle) return false;
if (!voice?.pendingAnswer?.()) return true;
manualOnly();
status("manual");
return false;
};
const after=(key = false) => {
if (!ready || !read || performance.now() - ready < settle) return false;
const cutAt = voice?.cutAt?.();
const blocked = cutAt !== undefined && (key || !(performance.now() - cutAt >= settle));
if (!blocked && !voice?.pendingAnswer?.()) return true;
manualOnly();
status("manual");
return false;
};
  const canConfirmByHand=mode?after:before;
  const finish=(answer=false,why="gone")=>{
    if (pending !== panel) return;
if (answer && !signal.aborted && !(performance.now() < expiresAt)) {
answer = false;
why = "timeout";
}
pending = null;
    result=({allow:1,no:2,stop:3,gone:4,timeout:5})[why];
    assert.equal(answer,result===1);
  };
  const key=mode?guarded(() => {
if (
!registered ||
pending !== panel ||
signal.aborted ||
!canConfirmByHand(true)
)
return;
onShortcut?.();
finish(true, "allow");
}):guarded(() => {
if (
!registered ||
pending !== panel ||
signal.aborted ||
!canConfirmByHand()
)
return;
onShortcut?.();
finish(true, "allow");
});
  if(stream===2)speech.loud=1;
  if([3,6,8,9,10].includes(stream))speech.active=true;
  if([4,5,7].includes(stream))heard.inFlight=1;
  if(stream!==0&&stream!==7)heard.gap();
  if(stream===4)heard.inFlight=0;
  if((stream===8||stream===9)&&delay>=200){
    tick+=200;
    speech.loud=stream===9?1:0;
    heard.gap();
  }
  if(stream===10)speech.active=true;
  let first;
  for(const op of sequences[seq]){
    tick=at+Number(op.slice(1));
    if(op[0]==="k")key();
    else respond({sender:panel.webContents,senderFrame:op[0]==="f"?{}:panel.webContents.mainFrame},
                 op[0]==="s"?"stop":op[0]!=="n");
    if(first===undefined)first=result;
  }
  assert(Number.isInteger(first)&&Number.isInteger(result));
  return [first,result];
}
function sweep(mode){
  const all=[],counts=[0,0,0,0,0,0];
  let early=0,repeat=0,later=0,fresh=0,ordinary=0,bad=0,refused=0;
  for(let s=0;s<11;s++)for(const d of delays)for(let w=0;w<10;w++)for(let q=0;q<sequences.length;q++){
    const [a,b]=exercise(mode,s,d,w,q);
    all.push(a*8+b);counts[b]++;
    const cut=[2,3,4,6,8,9].includes(s);
    const age=d-(s===9&&d>=200?200:0);
    if(!w&&cut){
      if(q<2&&age<400&&a===1)early++;
      if(q===5&&b===1)repeat++;
      if(!q&&age>=400&&a===1)later++;
      if(q===6&&!a&&b===1)fresh++;
      if((q===7&&age<400&&b===2)||(q===8&&b===3))refused++;
    }
    if(!w&&s<2&&q<2&&b===1)ordinary++;
    if((a===1||b===1)&&((w>0&&w<9)||[2,3,4].includes(q)||[5,7,10].includes(s))){
      if(!(w===3&&q!==2&&q!==3&&q!==4&&a!==1&&![5,7,10].includes(s)))bad++;
    }
  }
  return {n:all.length,trace:createHash("sha256").update(Buffer.from(all)).digest("hex"),
          counts,early,repeat,later,fresh,ordinary,refused,bad};
}
process.stdout.write(JSON.stringify([sweep(false),sweep(true)]));
