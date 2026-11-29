/**
 * StoryVerse AI — Distraction-Free Reader + AI Story Voice Reader Controller
 */
import { themeEngine } from "/frontend/theme-engine.js";
import { voiceEngine } from "/frontend/voice-engine.js";

document.addEventListener("DOMContentLoaded", () => {
  const shell = document.getElementById("sv-reader-shell");
  if (!shell) return;

  const storyId = Number(document.body.dataset.storyId || 0);
  const chapterId = Number(document.body.dataset.chapterId || 0);
  const storyGenre = document.body.dataset.storyGenre || "default";

  themeEngine.syncStoryTheme(storyId, storyGenre);

  // Font size controls (default 18px / 1.125rem)
  const prose = document.getElementById("sv-reader-prose");
  let fontSize = Number(localStorage.getItem("sv-reader-font-rem") || 1.125);
  const applyFont = () => {
    if (prose) prose.style.setProperty("--reader-font-size", `${fontSize.toFixed(2)}rem`);
    localStorage.setItem("sv-reader-font-rem", fontSize.toFixed(2));
  };
  applyFont();

  document.getElementById("sv-font-inc")?.addEventListener("click", () => {
    fontSize = Math.min(1.65, fontSize + 0.08);
    applyFont();
  });
  document.getElementById("sv-font-dec")?.addEventListener("click", () => {
    fontSize = Math.max(0.92, fontSize - 0.08);
    applyFont();
  });

  // Paper theme controls (light / sepia / dark)
  const siteMode = document.documentElement.getAttribute("data-color-mode") || "dark";
  const savedPaper = localStorage.getItem("sv-reader-paper") || (siteMode === "light" ? "light" : "dark");
  const syncPaperButtons = (activeMode) => {
    shell.setAttribute("data-paper", activeMode);
    document.querySelectorAll("[data-paper-btn]").forEach((btn) => {
      const isActive = btn.dataset.paperBtn === activeMode;
      btn.classList.toggle("btn-secondary", isActive);
      btn.classList.toggle("btn-ghost", !isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    });
  };
  syncPaperButtons(savedPaper);
  document.querySelectorAll("[data-paper-btn]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.paperBtn;
      localStorage.setItem("sv-reader-paper", mode);
      syncPaperButtons(mode);
    });
  });

  // AI Story Voice Reader (manual play only; paragraph highlighting + saved position)
  const playBtn = document.getElementById("sv-vr-play");
  const pauseBtn = document.getElementById("sv-vr-pause");
  const resumeBtn = document.getElementById("sv-vr-resume");
  const stopBtn = document.getElementById("sv-vr-stop");
  const restartBtn = document.getElementById("sv-vr-restart");
  const speedSelect = document.getElementById("sv-vr-speed");
  const voiceSelect = document.getElementById("sv-vr-voice");
  const vrStatus = document.getElementById("sv-vr-status");
  const vrWaveform = document.getElementById("sv-vr-waveform");

  const paraEls = prose ? Array.from(prose.querySelectorAll("p")) : [];
  const paragraphs = paraEls.map((el) => el.textContent.trim()).filter(Boolean);
  const posKey = `sv-voice-pos:${storyId}:${chapterId}`;
  let savedParaIdx = Math.min(Math.max(0, Number(localStorage.getItem(posKey) || 0)), Math.max(0, paragraphs.length - 1));

  const clearHighlight = () => {
    paraEls.forEach((p) => p.classList.remove("reader-para-active"));
  };

  const highlightParagraph = (idx) => {
    clearHighlight();
    const target = paraEls[idx];
    if (target) {
      target.classList.add("reader-para-active");
      target.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    savedParaIdx = idx;
    localStorage.setItem(posKey, String(idx));
    if (vrStatus) vrStatus.textContent = `Reading paragraph ${idx + 1} of ${paragraphs.length}`;
  };

  const setReaderButtons = (mode) => {
    if (!playBtn || !pauseBtn || !resumeBtn || !stopBtn) return;
    if (mode === "playing") {
      playBtn.disabled = true;
      pauseBtn.disabled = false;
      pauseBtn.hidden = false;
      resumeBtn.hidden = true;
      stopBtn.disabled = false;
      vrWaveform?.classList.add("is-active");
    } else if (mode === "paused") {
      playBtn.disabled = true;
      pauseBtn.hidden = true;
      resumeBtn.hidden = false;
      resumeBtn.disabled = false;
      stopBtn.disabled = false;
      vrWaveform?.classList.remove("is-active");
    } else {
      playBtn.disabled = !voiceEngine.supportsTTS || paragraphs.length === 0;
      pauseBtn.disabled = true;
      pauseBtn.hidden = false;
      resumeBtn.hidden = true;
      stopBtn.disabled = true;
      vrWaveform?.classList.remove("is-active");
    }
  };

  const populateVoices = () => {
    if (!voiceSelect || !voiceEngine.supportsTTS) return;
    const voices = voiceEngine.getVoices();
    if (!voices.length) return;
    const preferred = voiceEngine.getPreferredVoiceURI();
    voiceSelect.innerHTML = '<option value="">Default Browser Voice</option>';
    voices.slice(0, 30).forEach((v) => {
      const opt = document.createElement("option");
      opt.value = v.voiceURI;
      opt.textContent = `${v.name} (${v.lang})`;
      if (v.voiceURI === preferred) opt.selected = true;
      voiceSelect.appendChild(opt);
    });
  };

  if (!voiceEngine.supportsTTS) {
    setReaderButtons("idle");
    if (vrStatus) vrStatus.textContent = "Text-to-speech unsupported in this browser (text reading active)";
  } else {
    populateVoices();
    window.speechSynthesis.addEventListener?.("voiceschanged", populateVoices);
    if (speedSelect) {
      speedSelect.value = String(voiceEngine.getPreferredRate());
    }
    setReaderButtons("idle");
    if (vrStatus && savedParaIdx > 0) {
      vrStatus.textContent = `Paused at paragraph ${savedParaIdx + 1} of ${paragraphs.length}`;
    }
  }

  speedSelect?.addEventListener("change", () => {
    voiceEngine.setPreferredRate(Number(speedSelect.value));
    if (voiceEngine.seqActive) {
      startReadingFrom(savedParaIdx);
    }
  });

  voiceSelect?.addEventListener("change", () => {
    voiceEngine.setPreferredVoiceURI(voiceSelect.value);
    if (voiceEngine.seqActive) {
      startReadingFrom(savedParaIdx);
    }
  });

  const startReadingFrom = (startIndex) => {
    if (!paragraphs.length) return;
    const ok = voiceEngine.speakParagraphs(paragraphs, {
      startIndex,
      rate: Number(speedSelect?.value || 1),
      voiceURI: voiceSelect?.value || "",
      onParagraph: (idx) => {
        highlightParagraph(idx);
        setReaderButtons("playing");
      },
      onComplete: () => {
        clearHighlight();
        localStorage.setItem(posKey, "0");
        savedParaIdx = 0;
        setReaderButtons("idle");
        if (vrStatus) vrStatus.textContent = "Chapter audio finished";
      },
      onError: (msg) => {
        setReaderButtons("idle");
        if (vrStatus) vrStatus.textContent = msg;
      },
    });
    if (ok) setReaderButtons("playing");
  };

  playBtn?.addEventListener("click", () => startReadingFrom(savedParaIdx));
  restartBtn?.addEventListener("click", () => {
    savedParaIdx = 0;
    localStorage.setItem(posKey, "0");
    startReadingFrom(0);
  });
  pauseBtn?.addEventListener("click", () => {
    voiceEngine.pauseSpeaking();
    setReaderButtons("paused");
    if (vrStatus) vrStatus.textContent = `Paused at paragraph ${savedParaIdx + 1}`;
  });
  resumeBtn?.addEventListener("click", () => {
    voiceEngine.resumeSpeaking();
    setReaderButtons("playing");
    if (vrStatus) vrStatus.textContent = `Reading paragraph ${savedParaIdx + 1} of ${paragraphs.length}`;
  });
  stopBtn?.addEventListener("click", () => {
    voiceEngine.stopSpeaking();
    clearHighlight();
    setReaderButtons("idle");
    if (vrStatus) vrStatus.textContent = `Stopped (saved at paragraph ${savedParaIdx + 1})`;
  });

  // Scroll reading progress + periodic history sync
  const progressBar = document.getElementById("sv-reader-progress-fill");
  const progressText = document.getElementById("sv-reader-progress-label");
  let lastSavedPct = -1;

  const computeProgress = () => {
    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
    const pct = docHeight > 0 ? Math.min(100, Math.max(5, Math.round((window.scrollY / docHeight) * 100))) : 100;
    if (progressBar) progressBar.style.inlineSize = `${pct}%`;
    if (progressText) progressText.textContent = `${pct}% read`;
    return pct;
  };

  const persistProgress = async (pct) => {
    if (!storyId || !chapterId || Math.abs(pct - lastSavedPct) < 10) return;
    lastSavedPct = pct;
    try {
      await fetch("/api/reading-history", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ story_id: storyId, chapter_id: chapterId, progress_percent: pct }),
      });
    } catch {
      // Non-blocking background sync.
    }
  };

  window.addEventListener("scroll", () => {
    const pct = computeProgress();
    clearTimeout(window.__svProgTimer);
    window.__svProgTimer = setTimeout(() => persistProgress(pct), 700);
  }, { passive: true });
  persistProgress(computeProgress());

  // Bookmark current chapter
  const bmBtn = document.getElementById("sv-bookmark-chapter-btn");
  bmBtn?.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/bookmarks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ story_id: storyId, chapter_id: chapterId }),
      });
      const data = await res.json();
      if (!res.ok) {
        window.showToast?.(data.error || "Sign in to bookmark this chapter.");
        return;
      }
      bmBtn.textContent = data.bookmarked ? "Chapter Bookmarked" : "Bookmark Chapter";
      window.showToast?.(data.bookmarked ? "Chapter bookmarked!" : "Chapter bookmark removed.");
    } catch {
      window.showToast?.("Network error saving chapter bookmark.");
    }
  });

  // Chapter comment form
  const commentForm = document.getElementById("sv-chapter-comment-form");
  commentForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const content = commentForm.querySelector("[name='content']").value.trim();
    if (!content) return;
    try {
      const res = await fetch(`/api/chapters/${chapterId}/comments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content }),
      });
      const data = await res.json();
      if (!res.ok) {
        window.showToast?.(data.error || "Sign in to post a comment.");
        return;
      }
      window.showToast?.("Comment added!");
      window.location.reload();
    } catch {
      window.showToast?.("Unable to submit comment.");
    }
  });
});
