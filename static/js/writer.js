/**
 * StoryVerse AI — Writer Studio, Voice Dictation & AI Writing Assistant Controller
 */
import { voiceEngine } from "/frontend/voice-engine.js";

function wireVoiceDictation(btn, targetField, statusEl, waveEl) {
  if (!btn || !targetField) return;
  if (!voiceEngine.supportsSTT) {
    btn.disabled = true;
    btn.title = "Browser speech recognition is unavailable; type directly.";
    if (statusEl) statusEl.textContent = "Text mode";
    return;
  }

  let baseText = "";
  btn.addEventListener("click", () => {
    if (voiceEngine.isListening) {
      voiceEngine.stopListening();
      return;
    }
    baseText = targetField.value.trim();
    btn.classList.add("is-listening");
    waveEl?.classList.add("is-active");
    if (statusEl) statusEl.textContent = "Listening...";

    voiceEngine.startListening({
      onInterim: (interim) => {
        targetField.value = baseText ? `${baseText}\n\n${interim}` : interim;
      },
      onFinal: (finalText) => {
        targetField.value = baseText ? `${baseText}\n\n${finalText}` : finalText;
        if (statusEl) statusEl.textContent = "Transcribed — review & edit before saving";
      },
      onError: (errMsg) => {
        btn.classList.remove("is-listening");
        waveEl?.classList.remove("is-active");
        if (statusEl) statusEl.textContent = errMsg;
      },
      onEnd: () => {
        btn.classList.remove("is-listening");
        waveEl?.classList.remove("is-active");
      },
    });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const storyForm = document.getElementById("sv-create-story-form");
  const chapterForm = document.getElementById("sv-add-chapter-form");
  const publishDialog = document.getElementById("sv-publish-confirm-dialog");
  const confirmPublishBtn = document.getElementById("sv-confirm-publish-btn");
  let pendingPublishStoryId = null;

  storyForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const formData = new FormData(storyForm);
    const editId = storyForm.dataset.editId;
    const url = editId ? `/api/writer/stories/${editId}` : "/api/writer/stories";
    const method = editId ? "PUT" : "POST";
    try {
      const res = await fetch(url, { method, body: formData });
      const data = await res.json();
      if (!res.ok) {
        window.showToast?.(data.error || "Failed to save story.");
        return;
      }
      window.showToast?.(editId ? "Story updated!" : "Draft story created!");
      window.location.reload();
    } catch {
      window.showToast?.("Network error saving story.");
    }
  });

  chapterForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const storyId = chapterForm.querySelector("[name='story_id']").value;
    const title = chapterForm.querySelector("[name='title']").value.trim();
    const content = chapterForm.querySelector("[name='content']").value.trim();
    try {
      const res = await fetch(`/api/writer/stories/${storyId}/chapters`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, content }),
      });
      const data = await res.json();
      if (!res.ok) {
        window.showToast?.(data.error || "Could not add chapter.");
        return;
      }
      window.showToast?.("Chapter added to story!");
      window.location.reload();
    } catch {
      window.showToast?.("Network error adding chapter.");
    }
  });

  // Explicit publish confirmation flow
  document.querySelectorAll("[data-publish-story-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      pendingPublishStoryId = btn.dataset.publishStoryId;
      const titleEl = document.getElementById("sv-publish-story-title");
      if (titleEl) titleEl.textContent = btn.dataset.storyTitle || "this story";
      publishDialog?.showModal();
    });
  });

  confirmPublishBtn?.addEventListener("click", async () => {
    if (!pendingPublishStoryId) return;
    try {
      const res = await fetch(`/api/writer/stories/${pendingPublishStoryId}/publish`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirmed: true }),
      });
      const data = await res.json();
      if (!res.ok) {
        window.showToast?.(data.error || "Publish failed.");
        return;
      }
      publishDialog?.close();
      window.showToast?.("Story is now published!");
      window.location.reload();
    } catch {
      window.showToast?.("Network error publishing story.");
    }
  });

  document.querySelectorAll("[data-delete-story-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Delete this story and all its chapters?")) return;
      const id = btn.dataset.deleteStoryId;
      const res = await fetch(`/api/writer/stories/${id}`, { method: "DELETE" });
      if (res.ok) {
        window.showToast?.("Story deleted.");
        window.location.reload();
      } else {
        const data = await res.json();
        window.showToast?.(data.error || "Delete failed.");
      }
    });
  });

  // Voice Dictation for Chapter Content and AI Writing Assistant Idea
  wireVoiceDictation(
    document.getElementById("sv-writer-mic-chapter"),
    document.getElementById("ch-content"),
    document.getElementById("sv-writer-ch-status"),
    document.getElementById("sv-writer-ch-wave")
  );
  wireVoiceDictation(
    document.getElementById("sv-writer-mic-prompt"),
    document.getElementById("wa-prompt"),
    document.getElementById("sv-writer-wa-status"),
    document.getElementById("sv-writer-wa-wave")
  );

  // AI Writing Assistant (editable suggestions; writer chooses Accept / Reject)
  const assistForm = document.getElementById("sv-ai-write-form");
  const assistBox = document.getElementById("sv-ai-write-box");
  const assistOut = document.getElementById("sv-ai-write-output");
  const assistMeta = document.getElementById("sv-ai-write-meta");
  const acceptChapterBtn = document.getElementById("sv-ai-accept-chapter");
  const acceptDescBtn = document.getElementById("sv-ai-accept-desc");
  const listenSugBtn = document.getElementById("sv-ai-listen-suggestion");
  const rejectSugBtn = document.getElementById("sv-ai-reject-suggestion");

  assistForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const task = assistForm.querySelector("[name='task']").value;
    const text = assistForm.querySelector("[name='prompt_text']").value.trim();
    const genre = assistForm.querySelector("[name='genre']").value;
    if (!text || !assistBox || !assistOut) return;

    assistBox.hidden = false;
    assistOut.value = "Generating AI writing suggestions (editable draft only)...";
    if (assistMeta) assistMeta.textContent = "Processing through OrchestratorAgent...";

    try {
      const res = await fetch("/api/ai/writing-assist", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task, text, genre }),
      });
      const data = await res.json();
      if (!res.ok) {
        assistOut.value = data.error || "AI writing assist failed.";
        if (assistMeta) assistMeta.textContent = "Error";
        return;
      }
      assistOut.value = data.suggestion || "";
      if (assistMeta) {
        assistMeta.textContent = `${data.agent || "AIWritingAssistantAgent"} • ${
          data.ai_mode === "live" ? "Gemini Live" : "Demo Mode"
        } • Review or edit before accepting (never auto-published)`;
      }
    } catch {
      assistOut.value = "Network error contacting AI Writing Assistant.";
      if (assistMeta) assistMeta.textContent = "Network error";
    }
  });

  acceptChapterBtn?.addEventListener("click", () => {
    const chInput = document.getElementById("ch-content");
    if (!chInput || !assistOut) {
      window.showToast?.("Create a story first so the Chapter editor is available.");
      return;
    }
    const sug = assistOut.value.trim();
    if (!sug) return;
    chInput.value = chInput.value.trim() ? `${chInput.value.trim()}\n\n${sug}` : sug;
    chInput.focus();
    window.showToast?.("Inserted AI suggestion into Chapter Content for review.");
  });

  acceptDescBtn?.addEventListener("click", () => {
    const descInput = document.getElementById("st-desc");
    if (!descInput || !assistOut) return;
    const sug = assistOut.value.trim();
    if (!sug) return;
    descInput.value = sug;
    descInput.focus();
    window.showToast?.("Inserted AI suggestion into Story Synopsis.");
  });

  listenSugBtn?.addEventListener("click", () => {
    if (!assistOut) return;
    if (listenSugBtn.dataset.playing === "1") {
      voiceEngine.stopSpeaking();
      listenSugBtn.dataset.playing = "0";
      listenSugBtn.textContent = "Listen";
      return;
    }
    voiceEngine.speakText(assistOut.value, {
      onStart: () => {
        listenSugBtn.dataset.playing = "1";
        listenSugBtn.textContent = "Stop";
      },
      onEnd: () => {
        listenSugBtn.dataset.playing = "0";
        listenSugBtn.textContent = "Listen";
      },
      onError: (msg) => window.showToast?.(msg),
    });
  });

  rejectSugBtn?.addEventListener("click", () => {
    voiceEngine.stopSpeaking();
    if (assistOut) assistOut.value = "";
    if (assistBox) assistBox.hidden = true;
    window.showToast?.("Suggestion dismissed.");
  });
});
