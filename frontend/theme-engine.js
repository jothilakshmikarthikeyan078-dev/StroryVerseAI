/**
 * StoryVerse AI — Adaptive Theme Engine
 * Applies refined cosmic & genre-based theme configurations returned by the Adaptive Theme Agent.
 */
import { StoryVerseParticles } from "/frontend/particles.js";

const GENRE_THEME_PRESETS = {
  fantasy: {
    theme_key: "fantasy",
    primary: "#8b74f5",
    secondary: "#4da6e8",
    accent: "#f3c86b",
    particleMode: "stars",
    particleColor: "#fef0c7",
    label: "Astral Fantasy",
  },
  romance: {
    theme_key: "romance",
    primary: "#d95f8d",
    secondary: "#e5877e",
    accent: "#f2a8c2",
    particleMode: "petals",
    particleColor: "#fbd5e5",
    label: "Rosewood Romance",
  },
  horror: {
    theme_key: "horror",
    primary: "#c94a4a",
    secondary: "#6d2633",
    accent: "#d98245",
    particleMode: "fog",
    particleColor: "#cbd5e1",
    label: "Obsidian Horror",
  },
  adventure: {
    theme_key: "adventure",
    primary: "#2ca57e",
    secondary: "#3b8cc4",
    accent: "#e5a849",
    particleMode: "leaves",
    particleColor: "#c2f5e4",
    label: "Emerald Horizon",
  },
  mystery: {
    theme_key: "mystery",
    primary: "#4b7bec",
    secondary: "#38a3c7",
    accent: "#d9b25f",
    particleMode: "clues",
    particleColor: "#bfdbfe",
    label: "Midnight Noir",
  },
  "sci-fi": {
    theme_key: "sci-fi",
    primary: "#3b9cc2",
    secondary: "#6875e3",
    accent: "#7dd3fc",
    particleMode: "stars",
    particleColor: "#bae6fd",
    label: "Celestial Sci-Fi",
  },
  default: {
    theme_key: "cosmic",
    primary: "#7c6cf0",
    secondary: "#5b8def",
    accent: "#eab364",
    particleMode: "stars",
    particleColor: "#dbe4ff",
    label: "StoryVerse Cosmic",
  },
};

class ThemeEngine {
  constructor() {
    this.particles = null;
    this.currentTheme = "default";
  }

  init() {
    const canvas = document.getElementById("sv-particle-canvas");
    if (canvas) {
      this.particles = new StoryVerseParticles(canvas);
    }
    const initialGenre = document.body.dataset.storyGenre || "default";
    this.applyGenreTheme(initialGenre);
  }

  applyThemeConfig(config) {
    if (!config) return;
    const key = (config.theme_key || "default").toLowerCase();
    const preset = GENRE_THEME_PRESETS[key] || GENRE_THEME_PRESETS.default;
    const merged = { ...preset, ...config };
    const root = document.documentElement;
    root.setAttribute("data-genre-theme", key);
    if (merged.primary) root.style.setProperty("--genre-primary", merged.primary);
    if (merged.secondary) root.style.setProperty("--genre-secondary", merged.secondary);
    if (merged.accent) root.style.setProperty("--genre-accent", merged.accent);
    if (merged.glow) root.style.setProperty("--genre-glow", merged.glow);
    if (merged.hero_gradient) root.style.setProperty("--genre-hero-bg", merged.hero_gradient);

    const pColor = merged.particle_color || merged.particleColor || preset.particleColor;
    root.style.setProperty("--genre-particle-color", pColor);
    if (this.particles) {
      this.particles.setTheme({
        particleMode: merged.particle_mode || merged.particleMode || preset.particleMode,
        particleColor: pColor,
      });
    }

    const indicator = document.getElementById("sv-active-theme-label");
    if (indicator) {
      indicator.textContent = merged.theme_name || merged.label || key;
    }
    this.currentTheme = key;
  }

  applyGenreTheme(genreName) {
    const normalized = (genreName || "default").toLowerCase().trim();
    const preset = GENRE_THEME_PRESETS[normalized] || GENRE_THEME_PRESETS.default;
    this.applyThemeConfig(preset);
  }

  async syncStoryTheme(storyId, genreFallback) {
    this.applyGenreTheme(genreFallback || "default");
    if (!storyId) return;
    try {
      const res = await fetch("/api/ai/theme", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ story_id: Number(storyId) }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.theme) {
          this.applyThemeConfig(data.theme);
        }
      }
    } catch {
      // Fallback already applied above.
    }
  }
}

export const themeEngine = new ThemeEngine();
window.storyVerseTheme = themeEngine;
