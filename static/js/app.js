/**
 * StoryVerse AI — Core Application Shell Controller
 */
import { themeEngine } from "/frontend/theme-engine.js";
import { initAnimations } from "/frontend/animations.js";
import { voiceEngine } from "/frontend/voice-engine.js";

export function showToast(message, duration = 3200) {
  let toast = document.getElementById("sv-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "sv-toast";
    toast.className = "sv-toast";
    toast.setAttribute("role", "status");
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(window.__svToastTimer);
  window.__svToastTimer = setTimeout(() => {
    toast.hidden = true;
  }, duration);
}

window.showToast = showToast;

function initColorModeToggle() {
  const saved = localStorage.getItem("sv-color-mode");
  if (saved === "light" || saved === "dark") {
    document.documentElement.setAttribute("data-color-mode", saved);
  } else {
    document.documentElement.setAttribute("data-color-mode", "dark");
  }
  const btn = document.getElementById("sv-color-mode-btn");
  if (!btn) return;
  const syncLabel = () => {
    const mode = document.documentElement.getAttribute("data-color-mode") || "dark";
    const isDark = mode === "dark";
    btn.textContent = isDark ? "Light Mode" : "Cosmic Dark";
  };
  syncLabel();
  btn.addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-color-mode") || "dark";
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-color-mode", next);
    localStorage.setItem("sv-color-mode", next);
    syncLabel();
  });
}

function initVoiceGlobalToggle() {
  const btn = document.getElementById("sv-voice-global-toggle");
  if (!btn) return;
  const sync = () => {
    const enabled = voiceEngine.isVoiceRepliesEnabled();
    btn.textContent = enabled ? "Voice: On" : "Voice: Off";
    btn.setAttribute("aria-pressed", String(enabled));
    btn.classList.toggle("btn-secondary", enabled);
    btn.classList.toggle("btn-ghost", !enabled);
  };
  sync();
  btn.addEventListener("click", () => {
    const next = !voiceEngine.isVoiceRepliesEnabled();
    voiceEngine.setVoiceRepliesEnabled(next);
    sync();
    showToast(next ? "AI voice responses enabled for short answers." : "AI voice responses muted.");
  });
  window.addEventListener("sv:voice-pref-changed", sync);
}

function initGenreQuickSwitch() {
  const select = document.getElementById("sv-genre-preview-select");
  if (!select) return;
  select.addEventListener("change", () => {
    themeEngine.applyGenreTheme(select.value);
  });
}

function initStoryDetailInteractions() {
  const storyId = document.body.dataset.storyId;
  const storyGenre = document.body.dataset.storyGenre;
  if (storyId) {
    themeEngine.syncStoryTheme(storyId, storyGenre);
  }

  const bookmarkBtn = document.getElementById("sv-bookmark-btn");
  if (bookmarkBtn && storyId) {
    bookmarkBtn.addEventListener("click", async () => {
      try {
        const res = await fetch("/api/bookmarks", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ story_id: Number(storyId) }),
        });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || "Please sign in to bookmark stories.");
          return;
        }
        bookmarkBtn.textContent = data.bookmarked ? "Bookmarked" : "Bookmark Story";
        showToast(data.bookmarked ? "Added to your bookmarks!" : "Removed from bookmarks.");
      } catch {
        showToast("Network error while updating bookmark.");
      }
    });
  }

  const followBtn = document.getElementById("sv-follow-author-btn");
  if (followBtn) {
    followBtn.addEventListener("click", async () => {
      const authorId = followBtn.dataset.authorId;
      try {
        const res = await fetch(`/api/users/${authorId}/follow`, { method: "POST" });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || "Sign in to follow authors.");
          return;
        }
        followBtn.textContent = data.following ? "Following Author" : "Follow Author";
        showToast(data.following ? "Author followed!" : "Unfollowed author.");
      } catch {
        showToast("Unable to update follow status.");
      }
    });
  }

  const reviewForm = document.getElementById("sv-review-form");
  if (reviewForm && storyId) {
    reviewForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const rating = Number(reviewForm.querySelector("[name='rating']").value);
      const comment = reviewForm.querySelector("[name='comment']").value.trim();
      try {
        const res = await fetch(`/api/stories/${storyId}/reviews`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ rating, comment }),
        });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || "Could not submit review.");
          return;
        }
        showToast("Review published!");
        window.location.reload();
      } catch {
        showToast("Network error submitting review.");
      }
    });
  }

  const analyzeBtn = document.getElementById("sv-analyze-story-btn");
  const analysisBox = document.getElementById("sv-story-analysis-box");
  if (analyzeBtn && analysisBox && storyId) {
    analyzeBtn.addEventListener("click", async () => {
      analyzeBtn.disabled = true;
      analysisBox.hidden = false;
      analysisBox.textContent = "Analyzing story themes, characters, and mood...";
      try {
        const res = await fetch("/api/ai/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ story_id: Number(storyId) }),
        });
        const data = await res.json();
        if (!res.ok) {
          analysisBox.textContent = data.error || "Analysis failed.";
        } else {
          const a = data.analysis || {};
          analysisBox.textContent = "";
          const modeNote = document.createElement("p");
          modeNote.className = "badge";
          modeNote.textContent = data.ai_mode === "live" ? "Gemini Live Analysis" : "Demo Mode (Source-Grounded Analysis)";
          const summaryP = document.createElement("p");
          summaryP.textContent = `Summary: ${a.summary || "N/A"}`;
          const moodP = document.createElement("p");
          moodP.textContent = `Genre & Mood: ${a.genre || ""} — ${a.mood || ""}`;
          const charsP = document.createElement("p");
          charsP.textContent = `Key Characters: ${(a.characters || []).join(", ") || "None detected"}`;
          const themesP = document.createElement("p");
          themesP.textContent = `Themes: ${(a.themes || []).join(", ") || "General"}`;
          const eventsP = document.createElement("p");
          eventsP.textContent = `Key Events: ${(a.key_events || []).slice(0, 3).join(" | ") || "See chapters below"}`;

          const listenBtn = document.createElement("button");
          listenBtn.type = "button";
          listenBtn.className = "btn btn-secondary btn-sm";
          listenBtn.textContent = "Listen to Analysis";
          listenBtn.addEventListener("click", () => {
            if (listenBtn.dataset.playing === "1") {
              voiceEngine.stopSpeaking();
              listenBtn.dataset.playing = "0";
              listenBtn.textContent = "Listen to Analysis";
              return;
            }
            const spoken = `Summary: ${a.summary || ""}. Genre and mood: ${a.genre || ""}, ${a.mood || ""}. Characters: ${(a.characters || []).join(", ")}.`;
            voiceEngine.speakText(spoken, {
              onStart: () => {
                listenBtn.dataset.playing = "1";
                listenBtn.textContent = "Stop Audio";
              },
              onEnd: () => {
                listenBtn.dataset.playing = "0";
                listenBtn.textContent = "Listen to Analysis";
              },
              onError: (msg) => showToast(msg),
            });
          });

          analysisBox.append(modeNote, summaryP, moodP, charsP, themesP, eventsP, listenBtn);
        }
      } catch {
        analysisBox.textContent = "Network error while analyzing story.";
      } finally {
        analyzeBtn.disabled = false;
      }
    });
  }

  const reportForm = document.getElementById("sv-report-form");
  const reportDialog = document.getElementById("sv-report-dialog");
  const openReportBtn = document.getElementById("sv-open-report-btn");
  if (openReportBtn && reportDialog) {
    openReportBtn.addEventListener("click", () => reportDialog.showModal());
  }
  if (reportForm && storyId) {
    reportForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const reason = reportForm.querySelector("[name='reason']").value.trim();
      try {
        const res = await fetch(`/api/stories/${storyId}/report`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reason }),
        });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || "Failed to report story.");
          return;
        }
        reportDialog?.close();
        showToast("Report submitted for admin review.");
      } catch {
        showToast("Network error submitting report.");
      }
    });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  themeEngine.init();
  initColorModeToggle();
  initVoiceGlobalToggle();
  initGenreQuickSwitch();
  initStoryDetailInteractions();
  initAnimations();
});
