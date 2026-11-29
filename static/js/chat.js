/**
 * StoryVerse AI — Floating Multi-Agent AI Chat + Voice Companion
 */
import { voiceEngine } from "/frontend/voice-engine.js";

function appendChatMessage(container, role, text, meta = {}) {
  const bubble = document.createElement("div");
  bubble.className = `ai-msg ${role === "user" ? "ai-msg-user" : "ai-msg-bot"}`;
  bubble.textContent = text;

  if (role === "bot") {
    if (meta.agent || meta.ai_mode) {
      const tag = document.createElement("div");
      tag.style.fontSize = "0.75rem";
      tag.style.opacity = "0.8";
      tag.style.marginTop = "0.4rem";
      const modeLabel = meta.ai_mode === "live" ? "Gemini Live" : "Demo Mode";
      const toolsText = meta.tools_used && meta.tools_used.length ? ` • Tools: ${meta.tools_used.join(", ")}` : "";
      tag.textContent = `${meta.agent || "Orchestrator"} • ${modeLabel}${toolsText}`;
      bubble.appendChild(tag);
    }

    const actions = document.createElement("div");
    actions.className = "ai-msg-actions";

    const listenBtn = document.createElement("button");
    listenBtn.type = "button";
    listenBtn.className = "btn btn-ghost btn-sm";
    listenBtn.textContent = "Listen";
    listenBtn.disabled = !voiceEngine.supportsTTS;

    const stopBtn = document.createElement("button");
    stopBtn.type = "button";
    stopBtn.className = "btn btn-ghost btn-sm";
    stopBtn.textContent = "Stop";
    stopBtn.hidden = true;

    listenBtn.addEventListener("click", () => {
      if (listenBtn.dataset.state === "speaking") {
        voiceEngine.pauseSpeaking();
        listenBtn.dataset.state = "paused";
        listenBtn.textContent = "Resume";
        return;
      }
      if (listenBtn.dataset.state === "paused") {
        voiceEngine.resumeSpeaking();
        listenBtn.dataset.state = "speaking";
        listenBtn.textContent = "Pause";
        return;
      }
      voiceEngine.speakText(text, {
        onStart: () => {
          listenBtn.dataset.state = "speaking";
          listenBtn.textContent = "Pause";
          stopBtn.hidden = false;
        },
        onEnd: () => {
          listenBtn.dataset.state = "idle";
          listenBtn.textContent = "Listen";
          stopBtn.hidden = true;
        },
        onError: (msg) => {
          listenBtn.dataset.state = "idle";
          listenBtn.textContent = "Listen";
          stopBtn.hidden = true;
          window.showToast?.(msg);
        },
      });
    });

    stopBtn.addEventListener("click", () => {
      voiceEngine.stopSpeaking();
      listenBtn.dataset.state = "idle";
      listenBtn.textContent = "Listen";
      stopBtn.hidden = true;
    });

    actions.append(listenBtn, stopBtn);
    bubble.appendChild(actions);
  }

  container.appendChild(bubble);
  container.scrollTop = container.scrollHeight;
  return bubble;
}

document.addEventListener("DOMContentLoaded", () => {
  const fab = document.getElementById("sv-ai-fab");
  const panel = document.getElementById("sv-ai-panel");
  const closeBtn = document.getElementById("sv-ai-close");
  const form = document.getElementById("sv-ai-form");
  const input = document.getElementById("sv-ai-input");
  const messagesEl = document.getElementById("sv-ai-messages");
  const micBtn = document.getElementById("sv-ai-mic-btn");
  const statusEl = document.getElementById("sv-companion-voice-status");
  const waveformEl = document.getElementById("sv-companion-waveform");
  const noticeEl = document.getElementById("sv-ai-voice-notice");

  if (!fab || !panel || !form || !input || !messagesEl) return;

  const setNotice = (msg) => {
    if (!noticeEl) return;
    noticeEl.textContent = msg || "";
    noticeEl.hidden = !msg;
  };

  if (micBtn && !voiceEngine.supportsSTT) {
    micBtn.disabled = true;
    micBtn.title = "Speech recognition unavailable in this browser; use text input.";
  }

  window.addEventListener("sv:voice-state", (evt) => {
    const st = evt.detail?.state || "idle";
    if (statusEl) {
      statusEl.textContent = st.charAt(0).toUpperCase() + st.slice(1);
    }
    if (waveformEl) {
      waveformEl.classList.toggle("is-active", st === "listening" || st === "speaking");
    }
    if (micBtn) {
      micBtn.classList.toggle("is-listening", st === "listening");
    }
  });

  const togglePanel = (open) => {
    const shouldOpen = typeof open === "boolean" ? open : panel.hidden;
    panel.hidden = !shouldOpen;
    fab.setAttribute("aria-expanded", String(shouldOpen));
    if (shouldOpen) {
      input.focus();
    } else {
      voiceEngine.stopListening();
    }
  };

  fab.addEventListener("click", () => togglePanel());
  closeBtn?.addEventListener("click", () => togglePanel(false));

  micBtn?.addEventListener("click", () => {
    setNotice("");
    if (voiceEngine.isListening) {
      voiceEngine.stopListening();
      return;
    }
    voiceEngine.startListening({
      onInterim: (txt) => {
        input.value = txt;
        setNotice("Listening... review recognized text before sending.");
      },
      onFinal: (txt) => {
        input.value = txt;
        setNotice("Recognized speech ready — edit if needed, then press Send.");
      },
      onError: (errMsg) => {
        setNotice(errMsg);
      },
      onEnd: () => {
        input.focus();
      },
    });
  });

  document.querySelectorAll(".ai-suggestion-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      input.value = chip.dataset.prompt || chip.textContent.trim();
      togglePanel(true);
      form.requestSubmit();
    });
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    voiceEngine.stopListening();
    setNotice("");
    const message = input.value.trim();
    if (!message) return;

    appendChatMessage(messagesEl, "user", message);
    input.value = "";
    voiceEngine.setState("processing");

    const loadingBubble = document.createElement("div");
    loadingBubble.className = "ai-msg ai-msg-bot";
    loadingBubble.innerHTML = '<span class="sv-loading-dots" aria-label="Thinking"><span></span><span></span><span></span></span> Thinking...';
    messagesEl.appendChild(loadingBubble);
    messagesEl.scrollTop = messagesEl.scrollHeight;

    const storyId = document.body.dataset.storyId ? Number(document.body.dataset.storyId) : null;
    const chapterId = document.body.dataset.chapterId ? Number(document.body.dataset.chapterId) : null;
    const selectedPassage = window.getSelection ? window.getSelection().toString().trim() : "";

    try {
      const res = await fetch("/api/ai/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message,
          story_id: storyId,
          chapter_id: chapterId,
          selected_text: selectedPassage.slice(0, 1200),
        }),
      });
      const data = await res.json();
      loadingBubble.remove();
      voiceEngine.setState("idle");

      if (!res.ok) {
        appendChatMessage(messagesEl, "bot", data.error || "Unable to reach AI Orchestrator.");
        return;
      }

      const replyText = data.reply || "No response generated.";
      appendChatMessage(messagesEl, "bot", replyText, {
        agent: data.agent,
        ai_mode: data.ai_mode,
        tools_used: data.tools_used,
      });

      // Only auto-speak concise replies when user explicitly enabled Voice: On
      if (voiceEngine.isVoiceRepliesEnabled() && replyText.length <= 320) {
        voiceEngine.speakText(replyText);
      }

      if (data.theme && window.storyVerseTheme) {
        window.storyVerseTheme.applyThemeConfig(data.theme);
      }
    } catch {
      loadingBubble.remove();
      voiceEngine.setState("idle");
      appendChatMessage(messagesEl, "bot", "Network error communicating with StoryVerse.");
    }
  });
});
