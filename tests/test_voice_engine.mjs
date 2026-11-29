import assert from "node:assert/strict";

// Minimal DOM & Web Speech API mocks for testing frontend/voice-engine.js
const listeners = {};
const store = new Map();

globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
};

globalThis.CustomEvent = class CustomEvent {
  constructor(type, init = {}) {
    this.type = type;
    this.detail = init.detail;
  }
};

globalThis.document = {
  hidden: false,
  addEventListener: (ev, cb) => {
    listeners[`doc:${ev}`] = cb;
  },
};

const spokenUtterances = [];
let synthState = { speaking: false, paused: false };

class MockUtterance {
  constructor(text) {
    this.text = text;
    this.rate = 1;
    this.voice = null;
  }
}

class MockSpeechRecognition {
  start() {
    MockSpeechRecognition.lastInstance = this;
  }
  stop() {
    this.onend?.();
  }
}

globalThis.window = {
  addEventListener: (ev, cb) => {
    listeners[`win:${ev}`] = cb;
  },
  dispatchEvent: () => {},
  matchMedia: () => ({ matches: false }),
  SpeechSynthesisUtterance: MockUtterance,
  speechSynthesis: {
    get speaking() {
      return synthState.speaking;
    },
    get paused() {
      return synthState.paused;
    },
    getVoices: () => [{ name: "English Voice", lang: "en-US", voiceURI: "en-1" }],
    speak: (utt) => {
      spokenUtterances.push(utt);
      synthState.speaking = true;
      utt.onstart?.();
      utt.onend?.();
      synthState.speaking = false;
    },
    pause: () => {
      synthState.paused = true;
    },
    resume: () => {
      synthState.paused = false;
    },
    cancel: () => {
      synthState.speaking = false;
      synthState.paused = false;
    },
  },
  SpeechRecognition: MockSpeechRecognition,
};

const { voiceEngine } = await import("../frontend/voice-engine.js");

// 1. Capabilities check
const caps = voiceEngine.getCapabilities();
assert.equal(caps.tts, true);
assert.equal(caps.stt, true);

// 2. TTS single text + paragraph sequence
let visited = [];
const okSeq = voiceEngine.speakParagraphs(["First paragraph.", "Second paragraph."], {
  startIndex: 0,
  rate: 1.2,
  onParagraph: (idx) => visited.push(idx),
  onComplete: () => visited.push("done"),
});
assert.equal(okSeq, true);
assert.deepEqual(visited, [0, 1, "done"]);
assert.equal(spokenUtterances[0].rate, 1.2);

// 3. STT transcript + stop
let finalText = "";
const started = voiceEngine.startListening({
  onFinal: (txt) => {
    finalText = txt;
  },
});
assert.equal(started, true);
assert.equal(voiceEngine.isListening, true);
MockSpeechRecognition.lastInstance.onresult({
  resultIndex: 0,
  results: [{ isFinal: true, 0: { transcript: "Explain Lyra in chapter one" } }],
});
assert.equal(finalText, "Explain Lyra in chapter one");
voiceEngine.stopListening();
assert.equal(voiceEngine.isListening, false);

// 4. Mic permission denial handling
let deniedMsg = "";
voiceEngine.startListening({
  onError: (msg) => {
    deniedMsg = msg;
  },
});
MockSpeechRecognition.lastInstance.onerror({ error: "not-allowed" });
assert.match(deniedMsg, /permission denied/i);
assert.equal(voiceEngine.isListening, false);

// 5. Unsupported browser fallback
delete globalThis.window.SpeechRecognition;
delete globalThis.window.webkitSpeechRecognition;
let unsupportedMsg = "";
const startedUnsupported = voiceEngine.startListening({
  onError: (msg) => {
    unsupportedMsg = msg;
  },
});
assert.equal(startedUnsupported, false);
assert.match(unsupportedMsg, /unavailable/i);

console.log("VoiceEngine Node tests passed (capabilities, TTS sequence, STT, mic denial, unsupported fallback).");
