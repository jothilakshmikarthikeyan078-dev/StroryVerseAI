/**
 * StoryVerse AI — Shared Voice AI Engine (Web Speech API Synthesis + Recognition)
 * Honest browser-native TTS & STT with strict privacy (no background mic, no raw audio storage)
 * and graceful text fallback when speech APIs or microphone permissions are unavailable.
 */

const STORAGE_KEYS = {
  voiceReplies: "sv-voice-replies-enabled",
  rate: "sv-voice-rate",
  voiceURI: "sv-voice-uri",
};

class VoiceEngine {
  constructor() {
    this.state = "idle"; // idle | listening | processing | speaking
    this.recognition = null;
    this.isListening = false;
    this.seqActive = false;
    this.seqPaused = false;
    this.seqParagraphs = [];
    this.seqIndex = 0;
    this.seqCallbacks = {};
    this.seqToken = 0;

    if (typeof window !== "undefined") {
      // Ensure microphone is never left active if user navigates away or hides tab
      window.addEventListener("pagehide", () => {
        this.stopListening();
        this.stopSpeaking();
      });
      document.addEventListener("visibilitychange", () => {
        if (document.hidden && this.isListening) {
          this.stopListening();
        }
      });
    }
  }

  get supportsTTS() {
    return (
      typeof window !== "undefined" &&
      "speechSynthesis" in window &&
      typeof window.SpeechSynthesisUtterance !== "undefined"
    );
  }

  get supportsSTT() {
    return (
      typeof window !== "undefined" &&
      Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)
    );
  }

  getCapabilities() {
    return {
      tts: this.supportsTTS,
      stt: this.supportsSTT,
      provider: "Browser Web Speech API",
    };
  }

  setState(nextState, detail = "") {
    this.state = nextState;
    if (typeof window !== "undefined") {
      window.dispatchEvent(
        new CustomEvent("sv:voice-state", { detail: { state: nextState, detail } })
      );
    }
  }

  isVoiceRepliesEnabled() {
    return localStorage.getItem(STORAGE_KEYS.voiceReplies) === "true";
  }

  setVoiceRepliesEnabled(enabled) {
    localStorage.setItem(STORAGE_KEYS.voiceReplies, enabled ? "true" : "false");
    if (!enabled) {
      this.stopSpeaking();
    }
    window.dispatchEvent(
      new CustomEvent("sv:voice-pref-changed", { detail: { enabled: Boolean(enabled) } })
    );
  }

  getPreferredRate() {
    const val = Number(localStorage.getItem(STORAGE_KEYS.rate) || 1);
    return Number.isFinite(val) ? Math.min(2, Math.max(0.6, val)) : 1;
  }

  setPreferredRate(rate) {
    const clamped = Math.min(2, Math.max(0.6, Number(rate) || 1));
    localStorage.setItem(STORAGE_KEYS.rate, String(clamped));
  }

  getPreferredVoiceURI() {
    return localStorage.getItem(STORAGE_KEYS.voiceURI) || "";
  }

  setPreferredVoiceURI(uri) {
    localStorage.setItem(STORAGE_KEYS.voiceURI, uri || "");
  }

  getVoices() {
    if (!this.supportsTTS) return [];
    return window.speechSynthesis.getVoices() || [];
  }

  _resolveVoice(voiceURI) {
    const targetURI = voiceURI || this.getPreferredVoiceURI();
    const voices = this.getVoices();
    if (!voices.length) return null;
    if (targetURI) {
      const exact = voices.find((v) => v.voiceURI === targetURI);
      if (exact) return exact;
    }
    return voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("en")) || voices[0];
  }

  speakText(text, { rate, voiceURI, onStart, onEnd, onError } = {}) {
    if (!this.supportsTTS) {
      const msg = "Browser text-to-speech is not supported on this device.";
      onError?.(msg);
      return false;
    }
    const clean = (text || "").trim();
    if (!clean) return false;

    this.stopSpeaking();
    const utt = new window.SpeechSynthesisUtterance(clean);
    utt.rate = rate || this.getPreferredRate();
    const chosen = this._resolveVoice(voiceURI);
    if (chosen) utt.voice = chosen;

    utt.onstart = () => {
      this.setState("speaking");
      onStart?.();
    };
    utt.onend = () => {
      if (!this.seqActive) this.setState("idle");
      onEnd?.();
    };
    utt.onerror = (evt) => {
      if (!this.seqActive) this.setState("idle");
      onError?.(evt?.error || "Speech synthesis error.");
    };

    window.speechSynthesis.speak(utt);
    return true;
  }

  speakParagraphs(
    paragraphs,
    { startIndex = 0, rate, voiceURI, onParagraph, onComplete, onError } = {}
  ) {
    if (!this.supportsTTS) {
      onError?.("Browser text-to-speech is unavailable; continue reading in text mode.");
      return false;
    }
    if (!paragraphs || !paragraphs.length) {
      onError?.("No chapter paragraphs available to read.");
      return false;
    }

    this.stopSpeaking();
    this.seqToken += 1;
    const token = this.seqToken;
    this.seqActive = true;
    this.seqPaused = false;
    this.seqParagraphs = paragraphs;
    this.seqIndex = Math.max(0, Math.min(paragraphs.length - 1, startIndex));
    this.seqCallbacks = { rate, voiceURI, onParagraph, onComplete, onError };

    const playCurrent = () => {
      if (!this.seqActive || token !== this.seqToken) return;
      if (this.seqIndex >= this.seqParagraphs.length) {
        this.seqActive = false;
        this.setState("idle");
        onComplete?.();
        return;
      }
      const idx = this.seqIndex;
      const text = this.seqParagraphs[idx];
      onParagraph?.(idx);

      const utt = new window.SpeechSynthesisUtterance(text);
      utt.rate = this.seqCallbacks.rate || this.getPreferredRate();
      const chosen = this._resolveVoice(this.seqCallbacks.voiceURI);
      if (chosen) utt.voice = chosen;

      utt.onstart = () => {
        if (token === this.seqToken) this.setState("speaking");
      };
      utt.onend = () => {
        if (!this.seqActive || token !== this.seqToken) return;
        this.seqIndex += 1;
        playCurrent();
      };
      utt.onerror = (evt) => {
        if (token !== this.seqToken) return;
        if (evt?.error === "interrupted" || evt?.error === "canceled") return;
        this.seqActive = false;
        this.setState("idle");
        onError?.(evt?.error || "Unable to read paragraph aloud.");
      };
      window.speechSynthesis.speak(utt);
    };

    playCurrent();
    return true;
  }

  pauseSpeaking() {
    if (!this.supportsTTS) return;
    if (window.speechSynthesis.speaking && !window.speechSynthesis.paused) {
      window.speechSynthesis.pause();
      this.seqPaused = true;
      this.setState("idle", "Paused");
    }
  }

  resumeSpeaking() {
    if (!this.supportsTTS) return;
    if (window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
      this.seqPaused = false;
      this.setState("speaking");
    }
  }

  stopSpeaking() {
    this.seqToken += 1;
    this.seqActive = false;
    this.seqPaused = false;
    if (this.supportsTTS) {
      window.speechSynthesis.cancel();
    }
    if (!this.isListening) {
      this.setState("idle");
    }
  }

  startListening({ lang = "en-US", onInterim, onFinal, onError, onEnd } = {}) {
    if (!this.supportsSTT) {
      onError?.("Voice input is unavailable in this browser. Please type your text instead.");
      return false;
    }
    if (this.isListening) {
      this.stopListening();
      return false;
    }

    // Never keep TTS speaking over mic input
    this.stopSpeaking();

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRec();
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    recognition.continuous = false;

    let finalTranscript = "";
    this.recognition = recognition;
    this.isListening = true;
    this.setState("listening");

    recognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const res = event.results[i];
        const txt = res[0]?.transcript || "";
        if (res.isFinal) {
          finalTranscript += `${txt} `;
        } else {
          interim += txt;
        }
      }
      if (interim) onInterim?.(interim.trim());
      if (finalTranscript.trim()) onFinal?.(finalTranscript.trim());
    };

    recognition.onerror = (event) => {
      const code = event?.error || "unknown";
      const friendly = {
        "not-allowed": "Microphone permission denied. You can continue using text input anytime.",
        "service-not-allowed": "Microphone access is blocked by browser settings. Use text input instead.",
        "audio-capture": "No microphone was detected on this device.",
        "no-speech": "No speech was heard. Please try again or type your message.",
        aborted: "Voice listening stopped.",
      }[code] || `Speech recognition error (${code}). Use text input as fallback.`;
      this.isListening = false;
      this.recognition = null;
      this.setState("idle");
      onError?.(friendly, code);
    };

    recognition.onend = () => {
      this.isListening = false;
      this.recognition = null;
      if (this.state === "listening") {
        this.setState("idle");
      }
      onEnd?.(finalTranscript.trim());
    };

    try {
      recognition.start();
      return true;
    } catch (err) {
      this.isListening = false;
      this.recognition = null;
      this.setState("idle");
      onError?.(err?.message || "Unable to start microphone.");
      return false;
    }
  }

  stopListening() {
    if (this.recognition && this.isListening) {
      try {
        this.recognition.stop();
      } catch {
        // Ignore stop errors if already ended.
      }
    }
    this.isListening = false;
    this.recognition = null;
    if (this.state === "listening") {
      this.setState("idle");
    }
  }
}

export const voiceEngine = new VoiceEngine();
if (typeof window !== "undefined") {
  window.storyVerseVoice = voiceEngine;
}
