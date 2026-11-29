/**
 * StoryVerse AI — Admin Moderation & Category Controller
 */
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-admin-remove-story]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.adminRemoveStory;
      if (!confirm("Remove this story from the platform?")) return;
      const res = await fetch(`/api/admin/stories/${id}`, { method: "DELETE" });
      const data = await res.json();
      if (res.ok) {
        window.showToast?.("Story removed.");
        window.location.reload();
      } else {
        window.showToast?.(data.error || "Action failed.");
      }
    });
  });

  document.querySelectorAll("[data-resolve-report]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const reportId = btn.dataset.resolveReport;
      const action = btn.dataset.action || "dismissed";
      const res = await fetch(`/api/admin/reports/${reportId}/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: action }),
      });
      const data = await res.json();
      if (res.ok) {
        window.showToast?.("Report updated.");
        window.location.reload();
      } else {
        window.showToast?.(data.error || "Failed to update report.");
      }
    });
  });

  const catForm = document.getElementById("sv-admin-category-form");
  catForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = catForm.querySelector("[name='name']").value.trim();
    const theme_key = catForm.querySelector("[name='theme_key']").value.trim();
    const description = catForm.querySelector("[name='description']").value.trim();
    const res = await fetch("/api/admin/genres", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, theme_key, description }),
    });
    const data = await res.json();
    if (res.ok) {
      window.showToast?.("Genre category added!");
      window.location.reload();
    } else {
      window.showToast?.(data.error || "Could not create category.");
    }
  });
});
