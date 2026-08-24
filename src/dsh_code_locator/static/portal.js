(() => {
  "use strict";

  const form = document.querySelector(".launcher");
  if (!form) return;

  const launchButton = form.querySelector("[data-launch-button]");
  const summaryTarget = document.querySelector("[data-summary-target]");

  const selectedMode = () => form.querySelector('input[name="mode"]:checked');

  function updateModeSummary() {
    const modeName = selectedMode()?.closest("label")?.querySelector("strong")?.textContent?.trim() || "未选择模式";
    if (summaryTarget) {
      summaryTarget.textContent = `${modeName} · 预制代码与环境能力`;
    }
  }

  form.querySelectorAll('input[name="mode"]').forEach((input) => input.addEventListener("change", updateModeSummary));
  form.addEventListener("submit", () => {
    if (!launchButton) return;
    launchButton.disabled = true;
    launchButton.setAttribute("aria-busy", "true");
    const label = launchButton.querySelector("span");
    if (label) label.textContent = "正在准备 Workspace 与 Harness…";
  });

  updateModeSummary();
})();
