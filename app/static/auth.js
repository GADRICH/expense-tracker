document.addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-toggle]");
  if (!b) return;
  const input = document.getElementById(b.dataset.toggle);
  if (!input) return;
  const show = input.type === "password";
  input.type = show ? "text" : "password";
  b.textContent = show ? "Hide" : "Show";
  b.setAttribute("aria-label", show ? "Hide password" : "Show password");
});
