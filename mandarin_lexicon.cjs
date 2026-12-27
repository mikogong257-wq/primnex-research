"use strict";
// Prior vocabulary for a general-purpose desktop, fixed per recognition mode.
// Never interpolate a transcript, a filename, a prompt ID or test metadata.
const assert=require("node:assert/strict");
const crypto=require("node:crypto");
const prompts=Object.freeze({
  review:"普通话对话。回答可能是同意、拒绝、暂停、取消、停止或者还没决定。是否允许要听清楚，特别注意「不」「别」「先不要」。",
  command:"电脑语音助手。常用软件有文件管理器、计算器、浏览器、记事本。可以启动程序、切换窗口、关闭标签页，向上或向下滚动，左右滑动。"
});
const keys=Object.freeze(Object.fromEntries(Object.entries(prompts).map(([m,p])=>[m,
    "terms-"+crypto.createHash("sha256").update(p).digest("hex")])));
function lookup(key){
  const name=Object.keys(keys).find(m=>keys[m]===key);
  assert(name);
  return prompts[name];
}
module.exports={keys,lookup};
