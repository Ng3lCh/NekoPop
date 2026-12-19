"use strict";
document.querySelectorAll("[data-password-toggle]").forEach(button => {
  button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.passwordToggle);
    const visible = input.type === "password";
    input.type = visible ? "text" : "password";
    button.textContent = visible ? "Ocultar" : "Ver";
    button.setAttribute("aria-label", visible ? "Ocultar contraseña" : "Mostrar contraseña");
  });
});
document.querySelectorAll("[data-confirm]").forEach(form => {
  form.addEventListener("submit", event => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});
document.querySelectorAll(".alert-close").forEach(button => {
  button.addEventListener("click", () => button.closest(".alert").remove());
});
const menu = document.getElementById("menu-toggle");
if (menu) menu.addEventListener("click", () => {
  const open = document.getElementById("sidebar").classList.toggle("open");
  menu.setAttribute("aria-expanded", String(open));
});
const timer = document.getElementById("session-timer");
if (timer) {
  const duration = Number(timer.dataset.timeout);
  const seconds = document.getElementById("seconds");
  const progress = document.getElementById("session-progress");
  let deadline = Date.now() + Number(timer.dataset.remaining) * 1000;
  let checking = false;
  async function check() {
    if (checking) return;
    checking = true;
    try {
      const response = await fetch(timer.dataset.statusUrl, {cache:"no-store", credentials:"same-origin"});
      if (response.status === 401) {
        window.location.replace(timer.dataset.loginUrl);
        return;
      }
      if (!response.ok) throw new Error("Estado de sesión no disponible");
      const data = await response.json();
      if (!data.active) {
        window.location.replace(timer.dataset.loginUrl);
        return;
      }
      deadline = Date.now() + data.remaining * 1000;
    } catch {
      // No se prolonga la sesión. Reintenta en breve; el servidor sigue siendo la autoridad.
      seconds.textContent = "Verificando";
      await new Promise(resolve => setTimeout(resolve, 2000));
    } finally { checking = false; }
  }
  function tick() {
    const left = Math.max(0, Math.ceil((deadline-Date.now())/1000));
    if (!checking) seconds.textContent = left+" s";
    progress.style.width = Math.min(100,Math.max(0, left/duration*100))+"%";
    timer.classList.toggle("expiring",left<=10);
    if (left===0) check();
  }
  tick(); setInterval(tick,250);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });
  window.addEventListener("pageshow", event => { if (event.persisted) window.location.reload(); });
}
