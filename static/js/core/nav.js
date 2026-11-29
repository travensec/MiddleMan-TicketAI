// Off-canvas sidebar for narrow screens: a menu button in the top bar toggles it.

import { $ } from "./dom.js";

export function initMobileNav() {
  const app = $(".app");
  const button = $("#menu-btn");
  const close = () => { app.classList.remove("nav-open"); button.setAttribute("aria-expanded", "false"); };
  button.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = app.classList.toggle("nav-open");
    button.setAttribute("aria-expanded", String(open));
  });
  // Choosing anything in the sidebar, or tapping outside it, closes the menu.
  document.addEventListener("click", (e) => {
    if (!app.classList.contains("nav-open")) return;
    if (!e.target.closest(".sidebar") || e.target.closest("a, button")) close();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
}
