"use strict";
const assert=require("node:assert/strict");
const c=require("./mandarin_candidate.cjs");
const d=require("./mandarin_dsp.cjs");
const l=require("./mandarin_lexicon.cjs");
const interpret=t=>({"允许":"yes","取消":"no","停止":"stop"})[t]||"unknown";
function fusion(x,y){
  return c.resolve({text:x,key:"a"},y===undefined?undefined:{text:y,key:"b"},"review",interpret).text;
}
assert.equal(fusion("允许","允许"),"允许");
assert.equal(fusion("允许","取消"),"取消");
assert.equal(fusion("取消","允许"),"取消");
assert.notEqual(fusion("可以吗","允许"),"允许");
assert.notEqual(fusion("允许"),"允许");
assert.equal(c.clearVeto("请不要发送"),"取消");
assert.ok(l.lookup(l.keys.review).includes("拒绝"));
assert.equal(typeof d.variant,"function");
console.log("Mock interpreter checks passed");
