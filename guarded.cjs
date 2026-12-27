"use strict";
const LONG=false;
const measureAudio=(()=>{ const module={exports:{}};
// The voice shape: a mountain ridge that rises with the real microphone level.
const hash = (n) => {
  const s = Math.sin(n * 127.1) * 43758.5453;
  return s - Math.floor(s);
};
const noise = (x) => {
  const i = Math.floor(x);
  const f = x - i;
  const u = f * f * (3 - 2 * f);
  return hash(i) * (1 - u) + hash(i + 1) * u;
};
function ridge(x, seed) {
  let value = 0;
  let size = 0.56;
  let rate = 1;
  for (let octave = 0; octave < 6; octave++) {
    value +=
      size * (1 - Math.abs(2 * noise(x * rate + seed + octave * 17) - 1));
    size *= 0.46;
    rate *= 2.07;
  }
  return value;
}
function drawWave(canvas, level, time) {
  const ratio = Math.min(2, devicePixelRatio) || 1;
  const { clientWidth: width, clientHeight: height } = canvas;
  if (!width) return;
  if (canvas.width !== Math.round(width * ratio)) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  const context = canvas.getContext("2d");
  const style = getComputedStyle(canvas);
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  const base = height - 1.5;
  for (const [name, alpha, pace, stretch] of [
    ["--color-ice", 0.35, 1.7, 1.12],
    ["--color-text", 0.95, 1, 0.85],
  ]) {
    context.beginPath();
    context.moveTo(0, base);
    for (let x = 0; x <= width; x += 2) {
      const edge = Math.sin((Math.PI * x) / width);
      const peak = ridge((x / width) * 4.5 + time / (900 * pace), 5 + pace * 9);
      context.lineTo(
        x,
        base - edge * (2 + peak * (4 + level * 19) * (height / 26)) * stretch,
      );
    }
    context.lineTo(width, base);
    context.closePath();
    context.globalAlpha = alpha;
    context.fillStyle = style.getPropertyValue(name);
    context.fill();
  }
  context.globalAlpha = 1;
}
// Draws only while the canvas is on screen. Levels arrive with the audio.
class Wave {
  constructor(canvas) {
    this.canvas = canvas;
    this.level = this.target = 0;
    this.still = matchMedia("(prefers-reduced-motion: reduce)");
  }
  set(level) {
    this.target = Math.max(0, Math.min(1, level));
  }
  start() {
    if (this.frame) return;
    const step = (time) => {
      this.level += (this.target - this.level) * 0.22;
      drawWave(this.canvas, this.level, this.still.matches ? 0 : time);
      this.frame = requestAnimationFrame(step);
    };
    this.frame = requestAnimationFrame(step);
  }
  stop() {
    cancelAnimationFrame(this.frame);
    this.frame = null;
    this.level = this.target = 0;
  }
}
// A view can start between samples of a larger buffer. Only its own complete
// PCM16 samples belong to the microphone block.
function measureAudio(bytes) {
  const view = ArrayBuffer.isView(bytes)
    ? new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
    : new DataView(bytes);
  const count = Math.floor(view.byteLength / 2);
  let power = 0;
  for (let i = 0; i < count; i++) power += view.getInt16(2 * i, true) ** 2;
  const mean = count ? power / count : 0;
  // Speech sits between about -50 and -15 dB. Map that range to the ridge.
  const db = 10 * Math.log10(mean / 2 ** 30 + 1e-9);
  return { mean, level: Math.max(0, Math.min(1, (db + 52) / 36)) };
}
function loudness(bytes) {
  return measureAudio(bytes).level;
}
if (typeof module !== "undefined")
  module.exports = { loudness, measureAudio, ridge };

return module.exports.measureAudio;})();
const Speech=(()=>{ const module={exports:{}};
const canPreviewSpeech = () => { throw Error("preview not in scope"); };

// The renderer sends 20 ms mono PCM16 blocks at the provider’s native rate.
function wave(data, rate = 24000) {
  const h = Buffer.alloc(44);
  h.write("RIFF");
  h.writeUInt32LE(data.length + 36, 4);
  h.write("WAVEfmt ", 8);
  h.writeUInt32LE(16, 16);
  h.writeUInt16LE(1, 20);
  h.writeUInt16LE(1, 22);
  h.writeUInt32LE(rate, 24);
  h.writeUInt32LE(rate * 2, 28);
  h.writeUInt16LE(2, 32);
  h.writeUInt16LE(16, 34);
  h.write("data", 36);
  h.writeUInt32LE(data.length, 40);
  return "data:audio/wav;base64," + Buffer.concat([h, data]).toString("base64");
}
const audible = 380 ** 2;
function power(data, ceiling = Infinity) {
  let sum = 0;
  for (let i = 0; i < data.length; i += 2)
    sum += Math.min(data.readInt16LE(i) ** 2, ceiling);
  return sum / (data.length / 2);
}
function isLoud(data) {
  return power(data) > audible;
}
// A fan or a hissing headset can stay above the fixed limit all day, and then
// no request ever seems to end. Speech always has gaps, so the quietest moments
// of the last three seconds are the room itself.
class Room {
  levels = [];
  floor = 0;
  limit = audible;
  // A single hit on a key can carry more energy than a whole vowel. When
  // waiting for speech to begin, cap what its peak counts for. The audio itself
  // stays the same.
  loud(data, limitPeaks) {
    const level = power(data);
    this.levels.push(level);
    if (this.levels.length > 150) {
      this.levels.shift();
      this.floor = this.levels.toSorted((a, b) => a - b)[7];
      // Three times the room, but never more than clear speech, or nobody
      // could make a spoken “stop” heard. A room that is about as loud as
      // clear speech needs a little more than itself, or no request would end.
      this.limit = Math.max(
        audible,
        Math.min(
          this.floor * 3 ** 2,
          Math.max(4096 ** 2, this.floor * 1.7 ** 2),
        ),
      );
    }
    const { limit } = this;
    return (limitPeaks ? power(data, limit * 4 ** 2) : level) > limit;
  }
}
function noTranscript(client, pending) {
  // Clear any provisional words so they don't look like an accepted command.
  client.partial?.("");
  if (client.missed) return client.missed(!!pending?.brief);
  const message = "Whisper didn’t recognize a command. Try again or type it.";
  client.done(client.tr?.(message) ?? message);
}
// How long somebody can think in the middle of a sentence, in 20 ms blocks.
// Give a speaker a full second to pick up the sentence, plus a little room
// for the beginning of the next word to register.
const thinkingBlocks = 60;
const chineseThinkingBlocks = 90;
const incompleteChineseTail =
  /(?:[，,、；;]|(?:然后|然後|接着|接著|随后|隨後|并且|並且|而且|同时|同時|顺便|順便|但是|但|不过|不過|并|並|再|先))$/u;
const onsetBlocks = 4;
const previewBlocks = 15;
// Less sound than this, without any words in it, wasn't somebody speaking.
const briefBlocks = 15;
// A computer that needs this many milliseconds for a clip has none to spare for
// guesses that the next word throws away.
const slow = 600;
// What belongs to the clip being spoken now.
const clipState = [
  ...["parts", "active", "loud", "quiet", "attempts", "partialBlocks", "sound"],
  "limit",
  ...["pending", "partialRequest", "held", "wordless", "late", "skipPreviews"],
];
class Speech {
  // `working` says whether an earlier request is still under way.
  constructor(
    start,
    submit,
    prepare,
    rate = 24000,
    working = () => false,
    getLanguage = () => "",
  ) {
    this.working = working;
    this.getLanguage = getLanguage;
    this.room = new Room();
    this.rate = rate;
    // With direct audio there are no words yet to tell if this is a whole
    // command. Only a known local shortcut can take the shorter path.
    this.pauseBlocks = thinkingBlocks;
    this.prepare = prepare;
    this.start = start;
    this.submit = submit;
    this.late = [];
    this.reset();
  }
  get thinkingLimit() {
    const lang = this.getLanguage?.() || "";
    return /^zh(?:-|$)/i.test(lang) ? chineseThinkingBlocks : thinkingBlocks;
  }
  // `complete` says whether these words are a whole built-in command. It must
  // not act on them.
  useLocalTranscription(recognize, onPartial, complete = () => false) {
    this.pauseBlocks = 13;
    this.recognize = recognize;
    this.onPartial = onPartial;
    this.complete = complete;
  }
  discardTranscript() {
    this.pending?.controller.abort();
    this.pending = null;
  }
  discardPartial() {
    if (!this.partialRequest) return;
    // Cancelling the response doesn't guarantee the server stopped working.
    // Give the rest of this utterance to the final transcript.
    this.skipPreviews = true;
    this.partialRequest.controller.abort();
    this.partialRequest = null;
  }
  // Turn what was said so far into text, and note how long that took.
  async read(signal) {
    // Whisper can make up words for a clip that is only the room.
    if (!this.sound) return "";
    const started = performance.now();
    const audio = wave(Buffer.concat(this.parts), this.rate);
    const text = await this.recognize(audio, signal);
    this.took = performance.now() - started;
    return text?.trim();
  }
  // Whether there's time to transcribe words while they're still being said.
  get quick() {
    const every = previewBlocks * 20;
    return !(this.took >= every) && canPreviewSpeech(every);
  }
  startPartial() {
    if (!this.onPartial || this.parts.length < 12) return;
    // The work under way waits for this one, so it's worth the time anywhere.
    if (
      !this.undecided &&
      (this.skipPreviews || this.parts.length > 150 || !this.quick)
    )
      return;
    const controller = new AbortController();
    const request = { controller };
    this.partialRequest = request;
    this.read(controller.signal)
      .then((text) => {
        if (this.partialRequest !== request) return;
        this.heard(text);
        if (text) this.onPartial(text);
      })
      .catch(() => {})
      .finally(() => {
        if (this.partialRequest === request) this.partialRequest = null;
      });
  }
  async transcript(audio, signal, pending) {
    if (signal.aborted) {
      pending?.controller.abort(signal.reason);
      signal.throwIfAborted();
    }
    if (pending) {
      // A voice trial owns its own signal. Once end() hands off the clip,
      // reset() can no longer stop that local request.
      const caller = signal === pending.controller.signal ? null : signal;
      const cancel = () => pending.controller.abort(signal.reason);
      caller?.addEventListener("abort", cancel, { once: true });
      let text;
      try {
        text = await pending.result;
      } finally {
        caller?.removeEventListener("abort", cancel);
      }
      signal.throwIfAborted();
      const { error, last } = pending;
      // A timed-out clip already used the full Whisper budget. Other failures
      // get one more try.
      if (error && (last || error.cause?.name === "TimeoutError")) throw error;
      if (text || last) return text;
    }
    return this.recognize(audio, signal);
  }
  // Turn what was said so far into text, on this computer only.
  hear(last) {
    const controller = new AbortController();
    const pending = { controller, last };
    this.pending = pending;
    pending.result = this.read(controller.signal)
      .then(
        (text) => (pending.text = text),
        (error) => (pending.error = error),
      )
      .then(() => {
        pending.settled = true;
        if (this.pending === pending) {
          this.heard(pending.text);
          this.decide();
        }
        const clip = this.late.find((late) => late.pending === pending);
        if (clip) this.arrive(clip);
        return pending.text;
      });
  }
  // A sound during a request could be a door or a new instruction. The work
  // goes on until there are words, but no new step starts before that.
  get unclear() {
    return this.undecided || this.late.some(({ wordless }) => !wordless);
  }
  get undecided() {
    return this.held && !this.wordless;
  }
  heard(text) {
    if (!this.held) return;
    this.wordless = !text;
    if (!text) return;
    this.held = false;
    this.interject();
  }
  // The new instruction takes over. start() forgets every clip, and the person
  // may still be speaking.
  interject() {
    const { ...clip } = this;
    this.pending = this.partialRequest = null;
    this.late = [];
    this.start();
    for (const name of clipState) this[name] = clip[name];
  }
  // A clip that ended before it was turned into text. If that failed, nobody
  // knows what was said. It could have been “stop”.
  arrive(clip) {
    this.late = this.late.filter((late) => late !== clip);
    if (!clip.pending.text && !clip.pending.error) return;
    this.interject();
    this.submit(clip.audio, clip.pending);
  }
  // The shortest pause is over. A whole command ends the request. Anything
  // else gives the speaker time to go on.
  decide() {
    if (this.quiet < this.pauseBlocks || this.loud) return;
    const { pending } = this;
    if (!pending) return this.hear(true);
    if (!pending.settled || pending.stale) return;
    const { text, error, last } = pending;
    if (text) {
      if (!incompleteChineseTail.test(text) && this.complete(text)) this.end();
    } else if (last || error?.cause?.name === "TimeoutError") this.end();
    else this.hear(true);
  }
  end() {
    if (this.pending?.stale) this.discardTranscript();
    const { held, wordless } = this;
    if (held && !this.pending) this.hear(true);
    // The submitted turn now owns cancellation of the local request.
    const { pending } = this;
    this.pending = null;
    const audio = wave(Buffer.concat(this.parts), this.rate);
    if (pending) pending.brief = this.sound < briefBlocks;
    this.clear();
    if (held) {
      const clip = { audio, pending, wordless };
      this.late.push(clip);
      if (pending.settled) this.arrive(clip);
      return;
    }
    // Local transcription may still be running and may never need a picture.
    // Leave Stop in reach until the request actually asks for the screen.
    if (!this.recognize) this.prepare?.();
    this.submit(audio, pending);
  }
  reset() {
    this.clear();
    for (const { pending } of this.late) pending.controller.abort();
    this.late = [];
  }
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
  // The noise of a room starts a clip before anyone knows that it's the room.
  // Then keep only what stands out from it, and a moment before that. Twice the
  // level of the room is enough here, so that a soft first word stays.
  settle() {
    this.limit = this.room.limit;
    const clear = this.parts.map((data) => power(data) > this.room.floor * 4);
    const first = clear.findIndex((loud, i) => loud && clear[i + 1]);
    this.parts = this.parts.slice(first < 0 ? -14 : Math.max(0, first - 14));
    this.sound = first < 0 ? 0 : clear.filter(Boolean).length;
  }
  push(bytes) {
    const data = Buffer.from(bytes);
    if (data.length !== this.rate / 25) return;
    const loud = this.room.loud(data, !this.active && !!this.recognize);
    this.parts.push(data);
    if (!this.active) {
      if (this.parts.length > 14) this.parts.shift();
      this.loud = loud ? this.loud + 1 : 0;
      if (this.loud >= onsetBlocks) {
        const prefix = this.parts;
        // The work can end while its last interruption is still being read.
        this.held =
          !!this.recognize && (this.working() || this.late.length > 0);
        if (!this.held) this.start();
        this.parts = prefix;
        this.active = true;
        this.partialBlocks = 0;
        this.sound = onsetBlocks;
        this.limit = this.room.limit;
      }
    } else {
      if (this.room.limit > 2 * this.limit) this.settle();
      this.loud = loud ? this.loud + 1 : 0;
      if (loud) this.sound++;
      const limit =
        this.recognize || this.pauseBlocks === thinkingBlocks
          ? this.thinkingLimit
          : this.pauseBlocks;
      // Ignore brief noises in the middle of a pause. Near the end there
      // isn't time to distinguish a noise from the start of the next word,
      // so give the speaker the full pause again.
      const talking =
        loud &&
        (this.quiet < this.pauseBlocks ||
          this.loud >= onsetBlocks ||
          this.quiet >= limit - onsetBlocks);
      if (talking) this.discardTranscript();
      else if (loud && this.pending) this.pending.stale = true;
      if (!loud && !this.undecided) this.discardPartial();
      if (talking && !this.partialRequest) {
        this.partialBlocks++;
        // Find out sooner whether to stop the work under way.
        const enough = this.undecided && this.quick ? 8 : previewBlocks;
        if (this.partialBlocks >= enough) {
          this.partialBlocks = 0;
          this.startPartial();
        }
      }
      this.quiet = talking ? 0 : this.quiet + 1;
      // Only Whisper can start early. Keep every action, screenshot and remote
      // request behind the end of speech. Limit repeat work on the local
      // server during longer dictation.
      if (
        this.recognize &&
        this.quiet === this.pauseBlocks - 7 &&
        this.parts.length <= 150 &&
        this.attempts < (this.took > slow ? 1 : 2)
      ) {
        this.attempts++;
        this.hear(false);
      }
      if ((!loud && this.quiet >= limit) || this.parts.length >= 1500)
        this.end();
      else if (this.recognize) this.decide();
    }
  }
}
module.exports = { Speech, wave, isLoud, noTranscript };

return module.exports.Speech;})();
const Answer=(()=>{ const module={exports:{}};
// Hears “Allow” or the other button while a question is open. Speech becomes
// text on this computer, even when a live model was listening before.



const bare = (text) =>
  String(text)
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[’']/g, "")
    .replace(/[^\p{L}\p{M}\p{N}]+/gu, " ")
    .trim();
const refusals = [
  "no",
  "cancel",
  "stop",
  "stop listening",
  "dont",
  "no thanks",
  "dont do it",
  "取消",
  "算了",
  "不允许",
  "不允許",
  "不同意",
  "拒绝",
  "拒絕",
  "不要发送",
  "不要發送",
  "不发送",
  "不發送",
  "不要",
  "不要发",
  "不要發",
  "别发",
  "別發",
  "停止",
  "停止聆听",
  "停止聆聽",
];

// “Allow” counts only as the whole sentence. Saying no is easier on purpose.
function spokenAnswer(text, { yes, no }) {
  const said = bare(text);
  if (!said) return null;
  if ([bare(no), ...refusals].includes(said)) return false;
  // Only a veto can tolerate segmented characters or a stop homophone.
  const joined = said.replaceAll(" ", "");
  // Rejoin a complete, explicitly listed Mandarin veto. Never join approvals.
  if (/^\p{Script=Han}+$/u.test(joined) && refusals.includes(joined)) return false;
  if (
    /^(?:停止(?:[聆零][听聽])?|先?取消(?:[发發]送)?|不允[许許])$/u.test(
      joined,
    ) ||
    /^(?:先|暂时|暫時)?(?:不要?|不用|[别別])(?:[把將将][这這][条條])?(?:[发發]送?(?:出去|[这這][条條])?了?|扎送了?|翻了)$/u.test(
      joined,
    )
  )
    return false;
  // Keep quotes, questions and punctuation inside the utterance. Stripping
  // them to match a refusal is safe, but must not turn a question into yes.
  const plain = String(text)
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/[.!。]$/u, "");
  return plain === bare(yes) || plain === "allow" ? true : null;
}

class Answer {
  constructor({
    rate,
    words,
    transcribe,
    answer,
    level,
    status,
    canApprove = () => true,
  }) {
    this.controller = new AbortController();
    // Whatever was being said when the question appeared isn't an answer to it.
    this.quiet = 0;
    this.waited = 0;
    this.quietNotice = false;
    this.status = status;
    const { signal } = this.controller;
    this.level = level;
    this.canApprove = canApprove;
    this.inFlight = 0;
    this.overloaded = false;
    this.utterance = 0;
    this.speech = new Speech(
      () => {
        this.utterance++;
      },
      async (audio) => {
        const id = this.utterance;
        const eligible = this.eligible;
        // Keep room for one correction while an earlier clip is being read.
        // A skipped clip could have been a refusal, so the rest of this
        // question requires manual approval. A spoken veto still works.
        if (this.inFlight >= 2) {
          if (!this.overloaded) {
            this.overloaded = true;
            status?.("busy");
          }
          return;
        }
        this.inFlight++;
        let text;
        try {
          status?.("reading");
          if (signal.aborted) return;
          text = await transcribe(audio, signal);
        } catch {
          if (!signal.aborted && id === this.utterance) status?.("failed");
          return;
        } finally {
          this.inFlight--;
        }
        if (signal.aborted) return;
        const result = spokenAnswer(text, words);
        // Never let an older yes beat a correction. If two recognitions
        // overlap, either can veto. Wait for a fresh, unambiguous yes.
        if (result === false) return answer(false, text);
        if (id !== this.utterance || this.speech.active) return;
        if (this.overloaded) return status?.("manual");
        if (
          result === true &&
          eligible &&
          !this.speech.loud &&
          !this.inFlight &&
          this.canApprove()
        )
          return answer(true, text);
        status?.("repeat");
      },
      undefined,
      rate,
    );
    // A short approval answer keeps its own 360 ms pause.
    this.speech.pauseBlocks = 18;
  }
  audio(bytes) {
    if (this.controller.signal.aborted) return;
    // Only the same complete 20 ms blocks that Speech accepts can count
    // toward the quiet period or update the meter.
    if (bytes?.byteLength !== this.speech.rate / 25) return;
    if (!(bytes instanceof ArrayBuffer) && !ArrayBuffer.isView(bytes)) return;
    const data = Buffer.from(
      bytes.buffer ?? bytes,
      bytes.byteOffset,
      bytes.byteLength,
    );
    const { mean, level } = measureAudio(data);
    this.level?.(level);
    if (this.controller.signal.aborted) return;
    if (this.quiet < 8) {
      this.quiet = mean < 380 ** 2 ? this.quiet + 1 : 0;
      // Never lower the initial quiet gate to accept ongoing conversation.
      // Explain the delay once after two seconds of consecutive frames.
      this.waited++;
      if (this.overloaded) return;
      if (this.quiet === 8 && this.quietNotice) {
        this.quietNotice = false;
        this.status?.("ready");
      } else if (this.waited === 100 && this.quiet < 8 && !this.quietNotice) {
        this.quietNotice = true;
        this.status?.("quiet");
      }
      return;
    }
    // Capture eligibility at the first frame, before the onset detector has
    // accumulated four frames. A slow result must not outlive a scroll gate.
    if (!this.speech.active && !this.speech.loud)
      this.eligible = !this.inFlight && this.canApprove();
    this.speech.push(data);
  }
  gap() {
    if (this.controller.signal.aborted) return;
    // Never join the start of a refusal to the end of a different phrase.
    // Invalidate pending approvals, but let an outstanding veto still win.
    const cut = this.speech.active || this.speech.loud || this.inFlight;
    this.utterance++;
    this.eligible = false;
    this.speech.reset();
    this.quiet = 0;
    // A gap starts a new wait, even if an earlier prompt is still visible.
    this.waited = 0;
    if (cut && !this.overloaded) {
      this.overloaded = true;
      this.status?.("busy");
    }
  }
  close() {
    this.controller.abort();
    this.speech.reset();
  }
}
module.exports = { Answer, spokenAnswer };

return module.exports.Answer;})();

const question=(()=>{const module={exports:{}};
// Words for an approval. They come from what this computer can see: the action,
// the control's own name, the app in front and the exact text. The AI's own
// account of its plan never appears here.

// Show line breaks and hidden characters, so nothing in the text is invisible.
function visible(text) {
  return String(text)
    .replace(/\r\n?|\n/g, "↵\n")
    .replace(/\t/g, "⇥")
    .replace(/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}ᅟᅠㅤﾠ]/gu, (c, i, all) => {
      if (c === "\n") return c;
      // Emoji are often several characters joined by an invisible one.
      if (c === "‍" && /\p{Extended_Pictographic}️?$/u.test(all.slice(0, i)))
        return c;
      return (
        "[U+" +
        c.codePointAt(0).toString(16).toUpperCase().padStart(4, "0") +
        "]"
      );
    });
}
const macKeys = {
  primary: "⌘",
  meta: "⌘",
  ctrl: "⌃",
  alt: "⌥",
  shift: "⇧",
  enter: "Return",
  backspace: "Delete",
  delete: "Forward Delete",
  pageup: "Page Up",
  pagedown: "Page Down",
};
const otherKeys = {
  primary: "Ctrl",
  meta: "Win",
  enter: "Enter",
  pageup: "Page Up",
  pagedown: "Page Down",
};
function keyNames(chord, platform = process.platform) {
  const mac = platform === "darwin";
  const names = mac ? macKeys : otherKeys;
  return chord
    .split("+")
    .map((key) => names[key] || key[0].toUpperCase() + key.slice(1))
    .join(mac ? " " : " + ");
}

const verbs = {
  click: "Click “{name}”?",
  double_click: "Double-click “{name}”?",
  right_click: "Right-click “{name}”?",
};
function question(
  { step, item, kind, app, words = "", hand, browser },
  tr,
  { voice = false, keys = "", platform = process.platform } = {},
) {
  const { action } = step;
  const click = action.includes("click");
  const name =
    item &&
    (item.number ? item.number + " · " : "") +
      (browser ? visible(item.name) : item.name);
  const where = app?.name || "";
  let title;
  let details = "";
  let no = "Cancel";
  const pressing = () =>
    tr(
      where
        ? "Opensky will press {keys} in {app}."
        : "Opensky will press {keys}.",
      {
        keys: keyNames(step.text, platform),
        app: where,
      },
    );
  const clicking = () =>
    tr(
      where
        ? "Opensky will click “{name}” in {app}."
        : "Opensky will click “{name}”.",
      { name, app: where },
    );
  // What the click, key or text does, in the plainest terms we have.
  const effect = () => {
    if (action === "type") return "“" + visible(step.text) + "”";
    if (action === "press") return pressing();
    if (name) return clicking();
    return tr(
      "Opensky can’t read what this button does. Check the picture first.",
    );
  };
  if (browser && (action === "type" || action === "select")) {
    title =
      action === "select"
        ? tr("Choose an option for “{name}”?", { name })
        : tr("Replace text in “{name}”?", { name });
    details = tr("In {app}.", { app: where });
  } else if (kind === "pay") {
    title = tr("Pay for this?");
    details = effect();
    no = "Don’t pay";
  } else if (kind === "delete") {
    title = tr("Delete this?");
    details = effect();
    no = "Keep it";
  } else if (kind === "send") {
    title = tr("Send this?");
    details =
      words && action !== "type" ? "“" + visible(words) + "”" : effect();
    if (words && action !== "type") details += "\n" + effect();
    no = "Don’t send";
  } else if (kind === "run") {
    title = tr("Run this command?");
    details = action === "type" ? effect() : words ? visible(words) : effect();
    no = "Don’t run";
  } else if (kind === "move") {
    title = tr("Move or rename this?");
    details = effect();
  } else if (action === "record") {
    title = tr("Record your screen for {seconds} seconds?", {
      seconds: step.seconds,
    });
    details = tr(
      platform === "darwin"
        ? "Video only, no sound. It saves to your Movies folder."
        : "Video only, no sound. It saves to your Videos folder.",
    );
  } else if (action === "copy_region") {
    title = tr("Copy a picture of your screen?");
    details = tr("It replaces what’s on your clipboard.");
  } else if (action === "work_plan") {
    title = tr("Run {count} steps?", { count: step.count });
    details = step.details;
  } else if (action === "type") {
    title = tr("Type this?");
    details = effect();
  } else if (action === "press") {
    title = tr("Press {keys}?", { keys: keyNames(step.text, platform) });
    details = where ? tr("In {app}.", { app: where }) : "";
  } else if (name) {
    title = tr(verbs[action], { name });
    details =
      kind === "agree"
        ? tr("This can give access or accept terms.")
        : where && tr("In {app}.", { app: where });
  } else {
    title = tr("Click here?");
    details = effect();
  }
  if (browser && kind === "agree")
    details += "\n" + tr("In {app}.", { app: where });
  if (browser && item?.scope)
    details += "\n" + tr("Inside “{scope}”.", { scope: visible(item.scope) });
  if (browser && (action === "type" || action === "select"))
    details += "\n“" + visible(step.text) + "”";
  no = tr(no);
  const spoken = voice && !hand;
  const how = hand
    ? keys
      ? tr("Click Allow or press {keys}. Voice can’t approve this.", { keys })
      : tr("Click Allow to continue. Voice can’t approve this.")
    : spoken
      ? tr("Say “Allow” or “{no}”", { no })
      : keys && tr("{keys} allows. Esc cancels.", { keys });
  return { title, details, no, yes: tr("Allow"), how, spoken, click };
}
module.exports = { question, visible, keyNames };

return module.exports.question;})();
function makeReview({BrowserWindow,ipcMain,globalShortcut,screen,path,__dirname,everywhere,onTop,safeSend,performance,setTimeout,clearTimeout}){
let pending,
  counter = 0;
const shortcut = "CommandOrControl+Shift+Enter";
const width = 352;
const wait = 24000;
// A click that was already on its way shouldn't answer a new question.
const settle = 400;

function pictureOf(step, frame, item) {
  if (step.action.includes("click")) {
    const marker = {};
    const picture = region(frame, step, marker).toDataURL();
    // Ring the whole control when its size is known.
    if (item) {
      const size = nativeImage.createFromDataURL(frame).getSize();
      marker.w = (item.w * size.width) / 1000 || 0;
      marker.h = (item.h * size.height) / 1000 || 0;
    }
    return { picture, marker };
  }
  if (step.action !== "copy_region") return {};
  const image = region(frame, step),
    size = image.getSize();
  const picture = image
    .crop({
      x: Math.floor((size.width * step.x) / 1000),
      y: Math.floor((size.height * step.y) / 1000),
      width: Math.max(1, Math.floor((size.width * step.w) / 1000)),
      height: Math.max(1, Math.floor((size.height * step.h) / 1000)),
    })
    .resize(
      size.width * step.w > size.height * step.h
        ? { width: 320 }
        : { height: 180 },
    )
    .toDataURL();
  return { picture };
}

function approve(
  proposal,
  tr,
  {
    locale = "en",
    display,
    anchor,
    globalKeys = true,
    listen,
    onClick,
    onShortcut,
    onVisible,
    onEnd,
    onStop,
  } = {},
) {
  const { step, frame, signal } = proposal;
  if (signal.aborted || pending) return Promise.resolve(false);
  const mac = process.platform === "darwin";
  const describe = (keys) => question(proposal, tr, { voice: !!listen, keys });
  let words = describe("");
  const { picture, marker } = pictureOf(step, frame, proposal.item);
  return new Promise((resolve) => {
    const { workArea } = display || screen.getPrimaryDisplay();
    const { x, y, height } = workArea;
    // Drop down from the bar, so the question looks like part of it.
    const center = anchor?.center ?? x + workArea.width / 2;
    const top = anchor?.top ?? y + 7;
    const panel = new BrowserWindow({
      focusable: false,
      frame: false,
      transparent: true,
      resizable: false,
      hasShadow: mac,
      show: false,
      skipTaskbar: true,
      alwaysOnTop: true,
      width,
      height: 200,
      x: Math.round(
        Math.max(x, Math.min(center - width / 2, x + workArea.width - width)),
      ),
      y: Math.round(top),
      webPreferences: {
        sandbox: true,
        contextIsolation: true,
        // The hidden panel must decode the preview before it can be shown.
        backgroundThrottling: false,
        preload: path.join(__dirname, "review-preload.js"),
      },
    });
    let registered = false,
      ready = 0,
      read = false,
      voice;
    const available = () =>
      !panel.isDestroyed() &&
      !panel.webContents.isDestroyed?.() &&
      !panel.webContents.isCrashed?.();
    // Electron may invalidate the native handle between IPC delivery and
    // show/resize/send. Fail this question closed, never a later one.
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
    let scrollPrompt = false;
    // Keep one spoken retry. Once two answers remain unclear, change only
    // this question to manual approval. The listener can still veto it.
    let unclear = 0, startedAfterRead = false;
    const manualOnly = () => {
      if (!words.spoken || pending !== panel || panel.isDestroyed()) return;
      words = { ...words, spoken: false, how: tr("Choose by hand") };
      safeSend(panel.webContents, "review-manual", words.how);
    };
    const status = guarded((state) => {
      if (pending !== panel || panel.isDestroyed() || signal.aborted) return;
      if (state === "busy") manualOnly();
      if (state === "reading") startedAfterRead = read && words.spoken;
      // A rejected transcription leaves this listener open for another turn.
      // Startup failure and manual-only decisions still use the button prompt.
      if (state === "failed" && words.spoken) state = "repeat";
      if (state === "repeat" && startedAfterRead && words.spoken) {
        startedAfterRead = false;
        if (++unclear === 2) manualOnly();
      }
      scrollPrompt = !read && (state === "repeat" || state === "ready");
      let message;
      if (state === "failed") message = tr("Voice unavailable. Use buttons.");
      else if (state === "reading") message = tr("Recognizing locally…");
      else if (scrollPrompt) message = tr("Scroll to the end first");
      else if (!words.spoken) message = tr("Choose by hand");
      else if (state === "quiet") message = tr("Pause, then answer");
      else if (state === "ready") message = tr("Waiting for you");
      else message = tr("Didn’t catch that. Try again?");
      safeSend(panel.webContents, "review-status", message);
    });
    const canConfirmByHand = () => {
      if (!ready || !read || performance.now() - ready < settle) return false;
      if (!voice?.pendingAnswer?.()) return true;
      // A veto may be on its way. Drop this gesture rather than replaying
      // it later. A late spoken yes must not replace the dropped gesture.
      manualOnly();
      status("manual");
      return false;
    };
    const reached = guarded((event) => {
      if (!ready || pending !== panel || !trusted(event)) return;
      read = true;
      if (scrollPrompt) status("ready");
    });
    let shown = false;
    const painted = guarded((event, size) => {
      if (!trusted(event) || ready || pending !== panel) return;
      const tall = Math.min(
        height - 24,
        Math.max(120, Number.isFinite(size) ? Math.ceil(size) : 200),
      );
      panel.setBounds({
        ...panel.getBounds(),
        width,
        height: tall,
        y: Math.round(Math.max(y, Math.min(top, y + height - tall))),
      });
      shown = true;
      onVisible?.(true);
      if (pending !== panel) return;
      panel.showInactive();
      if (pending !== panel) return;
      ready = performance.now();
      // Start after the question is on screen. Only a whole “Allow” counts,
      // and paying, deleting and running commands can’t be allowed this way.
      if (!listen) return;
      try {
        const listener = listen({
          words: { yes: words.yes, no: words.no },
          canApprove: () =>
            pending === panel && !signal.aborted && words.spoken && read,
          answer: guarded((yes) => {
            if (pending !== panel) return;
            if (!yes) finish(false, "no");
            else if (words.spoken && read) finish(true, "allow");
          }),
          level: guarded((value) => {
            if (pending === panel && !panel.isDestroyed())
              safeSend(panel.webContents, "level", value);
          }),
          status,
        });
        if (pending === panel) voice = listener;
        else listener?.close();
      } catch {
        // The local listener is optional. Leave the decision on screen.
        manualOnly();
        status("failed");
      }
    });
    const finish = (answer = false, why = "gone") => {
      if (pending !== panel) return;
      // A busy event loop can deliver a click, shortcut or local transcript
      // before the overdue timer. Decide by arrival time, never by queue order.
      if (answer && !signal.aborted && !(performance.now() < expiresAt)) {
        answer = false;
        why = "timeout";
      }
      pending = null;
      clearTimeout(timer);
      signal.removeEventListener("abort", cancel);
      ipcMain.off("opensky:review", respond);
      ipcMain.off("opensky:painted", painted);
      ipcMain.off("opensky:read", reached);
      if (registered) {
        try {
          globalShortcut.unregister(shortcut);
        } catch {
          // An OS shortcut failure must not strand the listener or decision.
          // A leftover callback can never act on a different panel.
        }
      }
      let intact = true;
      const release = (fn) => {
        try {
          fn();
        } catch {
          intact = false;
        }
      };
      release(() => voice?.close());
      release(() => {
        if (!panel.isDestroyed()) panel.destroy();
      });
      if (!intact)
        release(() => {
          if (!panel.isDestroyed()) panel.hide?.();
        });
      if (shown) release(() => onVisible?.(false));
      const allowed = answer && !!ready && !signal.aborted && intact;
      release(() =>
        onEnd?.(allowed ? "allow" : answer || !intact ? "gone" : why, words),
      );
      resolve(allowed && intact && !signal.aborted);
    };
    const cancel = () => finish(false);
    pending = panel;
    counter++;
    const expiresAt = performance.now() + wait;
    const timer = setTimeout(() => finish(false, "timeout"), wait);
    signal.addEventListener("abort", cancel, { once: true });
    ipcMain.on("opensky:review", respond);
    ipcMain.on("opensky:painted", painted);
    ipcMain.on("opensky:read", reached);
    try {
      panel.webContents.once("preload-error", cancel);
      panel.on("closed", cancel);
      panel.once("unresponsive", cancel);
      panel.webContents.once("render-process-gone", cancel);
      panel.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
      panel.webContents.on("will-navigate", (e) => e.preventDefault());
      panel.setContentProtection(true);
      onTop(panel);
      everywhere(panel);
      panel
        .loadFile(path.join(__dirname, "review.html"))
        .then(() => {
          if (pending !== panel) return;
          // Advertise only a key that we actually own. Until the question has
          // appeared and been read, a key press must have no effect.
          if (globalKeys) {
            try {
              registered = globalShortcut.register(
                shortcut,
                guarded(() => {
                  if (
                    !registered ||
                    pending !== panel ||
                    signal.aborted ||
                    !canConfirmByHand()
                  )
                    return;
                  onShortcut?.();
                  finish(true, "allow");
                }),
              );
            } catch {
              registered = false;
            }
            if (registered)
              words = describe(mac ? "⌘ ⇧ Return" : "Ctrl + Shift + Enter");
          }
          panel.webContents.send("proposal", {
            ...words,
            locale,
            picture,
            marker,
            platform: process.platform,
            waiting: tr("Waiting for you"),
            stop: tr("Stop"),
            scroll: tr("Scroll to the end first"),
          });
        })
        .catch(cancel);
    } catch {
      cancel();
    }
  });
}

return {approve,active:()=>!!pending};
}
const table={"Cancel": "\u53d6\u6d88", "Allow": "\u5141\u8bb8", "Choose by hand": "\u8bf7\u624b\u52a8\u70b9\u9009", "Waiting for you": "\u7b49\u5f85\u4f60\u7684\u56de\u5e94", "Pause, then answer": "\u8bf7\u7a0d\u505c\u4e00\u4e0b\u518d\u56de\u7b54", "Scroll to the end first": "\u8bf7\u5148\u6eda\u52a8\u5230\u672b\u5c3e", "Voice unavailable. Use buttons.": "\u8bed\u97f3\u6682\u4e0d\u53ef\u7528\uff0c\u8bf7\u70b9\u6309\u94ae", "Didn\u2019t catch that. Try again?": "\u6ca1\u6709\u542c\u6e05\u3002\u518d\u8bf4\u4e00\u6b21\uff1f", "Recognizing locally\u2026": "\u6b63\u5728\u672c\u673a\u8bc6\u522b\u2026", "Stop": "\u505c\u6b62"};
const [candidate,realTime,rounds]=[true, false, 4];
const logs=[];
// Offline Windows holdout. Both IPC and time are local objects. No real approval.
const assert = require("node:assert/strict");
const {EventEmitter, getEventListeners} = require("node:events");
let now = 500, panel, timer, combo;
const ipcMain = new EventEmitter();
class Window extends EventEmitter {
  constructor() {
    super();
    this.webContents = Object.assign(new EventEmitter(), {
      mainFrame:{}, setWindowOpenHandler(){}, send(){}
    });
    panel=this;
  }
  setContentProtection(){}
  loadFile(){return Promise.resolve();}
  getBounds(){return {};}
  setBounds(){}
  showInactive(){}
  isDestroyed(){return !!this.gone;}
  destroy(){assert.ok(!this.gone);this.gone=true;this.emit("closed");}
}
const {approve,active}=makeReview({
  BrowserWindow:Window, ipcMain,
  globalShortcut:{
    register(_key, cb){assert.ok(!combo);combo=cb;return true;},
    unregister(){assert.ok(combo);combo=null;}
  },
  screen:{getPrimaryDisplay:()=>({workArea:{x:0,y:0,width:960,height:620}})},
  path:{join:()=>""},__dirname:"",everywhere(){},onTop(){},safeSend(sender,...args){assert.equal(sender,panel.webContents);logs.push(args);},
  performance:{now:()=>now},
  setTimeout(cb,ms){assert.equal(ms,24000);assert.ok(!timer);timer=cb;return cb;},
  clearTimeout(cb){assert.equal(cb,timer);timer=null;}
});
const tr=(k,values={})=>(table[k]??k).replace(/\{(\w+)\}/g,(_,p)=>values[p]);

function listenForAnswer({ words, answer: reply, level, canApprove, status }) {
  const language = speechLanguage();
  const heard = new Answer({
    rate: live?.rate || 24000,
    words,
    level,
    canApprove,
    status,
    answer: (allowed, text) => {
      if (spokenStop(text)) return stop();
      reply(allowed);
    },
    transcribe: (audio, signal) =>
      transcribe(audio, fetch, signal, language, tr, "review"),
  });
  answer = heard;
  return {
    pendingAnswer() {
      // Include the first voiced blocks, before the detector opens a turn.
      return heard.inFlight > 0 || heard.speech.active || heard.speech.loud > 0;
    },
    close() {
      heard.close();
      if (answer === heard) answer = null;
    },
  };
}
// App source fragments and synthetic clock are prefixed by pending_veto.py.
// No operational callback, real window, model call or device is present.
const tests=["onset","active","pending","split","overlap","gap","overload","retry","error","yes",
             "cancel","stop","lost","abort","expire","early","late","normal","silent","automatic",
             "unread","foreign","deny_before","faint_tick","settled"];
const samples=[16000,24000,44100,48000], gestures=["button","key"];
const rows=[];
const fetch=null;
let live,answer=null,requests=[],old;
function speechLanguage(){return "zh-CN";}
function spokenStop(){return false;} // no stop words in the transcriber stub
function stop(){assert.fail("unexpected speech stop");}
function transcribe(wav,channel,signal,language,localize,mode){
  assert(!signal.aborted&&channel===null&&mode==="review"&&language==="zh-CN"&&localize===tr);
  assert.equal(Buffer.from(wav.split(",")[1],"base64").readUInt32LE(24),live.rate);
  const job=Promise.withResolvers();
  requests.push({...job,signal,settled:false});
  return job.promise;
}
async function trial(rate,gesture,hand,op){
  assert(!active()&&!answer&&!timer&&!combo);
  live={rate};requests=[]; logs.length=0;
  const ac=new AbortController(), ends=[];
  let released=0,stopped=0,accepted=0;
  const start=now+=26000,stopAt=start+24000;
  let mic,config;
  const result=approve({step:{action:"type",text:"sample"},kind:hand?"send":"move",
    hand,signal:ac.signal},tr,{
    locale:"zh-CN",globalKeys:true,
    listen:op==="silent"?undefined:cfg=>{
      config=cfg;
      const handle=listenForAnswer(cfg);
      mic=answer;
      return {...handle,close(){released++;handle.close();}};
    },
    onClick(yes){if(yes)accepted++;},
    onShortcut(){accepted++;},onStop(){stopped++;},
    onEnd(why){ends.push(why);}
  });
  const win=panel, sender=win.webContents;
  const emit=(name,value,foreign=false)=>ipcMain.emit("opensky:"+name,
    {sender,senderFrame:foreign?{}:sender.mainFrame},value);
  await Promise.resolve();await Promise.resolve();
  const alarm=timer,key=combo;
  now+=5;emit("painted",170);
  assert(active()&&key&&alarm);
  const click=()=>emit("review",true),confirm=gesture==="button"?click:key;
  if(old){const count=logs.length;old();assert(active()&&logs.length===count&&!accepted);}
  if(op!=="unread")emit("read");
  const loud=Buffer.alloc(rate/25),silence=Buffer.alloc(rate/25);
  for(let i=0;i<loud.length;i+=2)loud.writeInt16LE(4800,i);
  function feed(n,buf){for(let i=0;i<n;i++){now+=20;mic.audio(buf);}}
  function utter(){
    const n=requests.length;
    feed(10,loud);feed(18,silence);
    assert.equal(requests.length,n+1);
    return n;
  }
  async function resolve(i,value){
    const job=requests[i];assert(!job.settled);job.settled=true;
    if(value===null)job.reject(new Error("offline fixture"));else job.resolve(value);
    await Promise.resolve();await Promise.resolve();
  }
  if(mic)feed(8,silence);
  now=start+(op==="early"?404:405); // stable at start + 405
  let held=0,settled=0,again=0;
  if(["normal","silent","settled"].includes(op)){
    if(op==="settled")await resolve(utter(),"请稍等");
    confirm();
  }else if(op==="early"){
    confirm();held=+active();
    if(held){now++;confirm();again++;}
  }else if(op==="late"){
    now=stopAt;confirm();
  }else if(op==="unread"){
    confirm();assert(active());
    emit("read",undefined,true);confirm();assert(active());
    emit("read");confirm();
  }else if(op==="foreign"){
    emit("review",true,true);assert(active());
    await resolve(utter(),"取消");
  }else if(op==="automatic"){
    await resolve(utter(),"允许");
    if(hand){assert(active());await resolve(utter(),"不同意");}
  }else if(op==="deny_before"){
    await resolve(utter(),"不同意");confirm();
  }else if(["cancel","stop","abort","lost","expire"].includes(op)){
    const id=utter();
    if(op==="cancel")emit("review",false);
    if(op==="stop")emit("review","stop");
    if(op==="lost")win.destroy();
    if(op==="abort")ac.abort();
    if(op==="expire"){now=stopAt;alarm();}
    assert(!active());
    await resolve(id,"允许");confirm();
  }else{
    const tick=op==="faint_tick";
    const ahead=op==="onset"||tick?1:op==="active"?8:0;
    if(ahead)feed(ahead,loud);
    else{
      utter();
      if(op==="gap")mic.gap();
      if(op==="overlap"||op==="overload")utter();
      if(op==="overload"){feed(10,loud);feed(18,silence);assert.equal(requests.length,2);}
    }
    confirm();held=+active();
    if(held)assert(!accepted&&!config.canApprove()&&timer===alarm);
    if(ahead){
      if(!tick)feed(10-ahead,loud);
      feed(18,silence);
      if(held)assert.equal(requests.length,+!tick);
    }
    if(requests.length===2){
      await resolve(1,"允许");
      if(held){confirm();assert(active()&&!accepted);}
    }
    if(requests.length)await resolve(0,op==="retry"?"我没想好":op==="error"?null:
      op==="yes"?"允许":op==="split"?"不，同意":"取消");
    settled=+active();
    if(settled){
      assert(!accepted&&!config.canApprove());
      if(["retry","yes","error","faint_tick"].includes(op)){
        // No deferred click. A fresh action is required.
        now+=550;confirm();again++;
      }else{now=stopAt;alarm();}
    }
  }
  assert(!active()&&!timer&&!combo&&!answer&&win.isDestroyed());
  const value=await result;
  assert(ends.length===1&&value===(ends[0]==="allow")&&stopped===+(op==="stop"));
  assert.equal(released,+(op!=="silent"));
  assert(requests.every(x=>x.settled&&x.signal.aborted));
  assert(!mic||(!mic.inFlight&&mic.controller.signal.aborted));
  assert(!getEventListeners(ac.signal,"abort").length&&!ipcMain.eventNames().length);
  old=()=>{alarm();key();click();if(mic)mic.audio(loud);};
  rows.push([rate,gesture,+hand,op,held,settled,again,ends[0],released]);
}
(async()=>{
 for(const rate of samples)for(const gesture of gestures)for(const hand of [false,true]){
   const order=tests.slice();
   if(hand)order.reverse();
   if(gesture==="button")order.push(...order.splice(0,8));
   for(const action of order)await trial(rate,gesture,hand,action);
 }
 console.log(JSON.stringify(rows));
})().catch(e=>{console.error(e.name,e.code,e.stack?.match(/\[stdin\]:\d+:\d+/)?.[0]);process.exitCode=1;});
