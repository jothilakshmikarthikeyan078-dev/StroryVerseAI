/**
 * StoryVerse AI — Subtle Motion & Page Entry Choreography
 */
export function initAnimations() {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const shell = document.querySelector(".sv-app-shell");
  if (shell) {
    shell.classList.add("is-ready");
  }
  if (reduced || typeof window.gsap === "undefined") return;

  const gsap = window.gsap;
  const heroEls = document.querySelectorAll(".sv-hero-title, .sv-hero-sub, .sv-search-bar");
  if (heroEls.length > 0) {
    gsap.from(heroEls, {
      y: 12,
      opacity: 0,
      duration: 0.55,
      stagger: 0.06,
      ease: "power2.out",
      clearProps: "transform,opacity",
    });
  }

  const cards = document.querySelectorAll(".story-card");
  if (cards.length > 0) {
    gsap.from(cards, {
      y: 14,
      opacity: 0,
      duration: 0.45,
      stagger: 0.04,
      ease: "power2.out",
      clearProps: "transform,opacity",
    });
  }
}
