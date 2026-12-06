document.documentElement.dataset.theme = localStorage.getItem("theme") || "light";
addEventListener("DOMContentLoaded", () => {
  const b = document.getElementById("theme");
  if (!b) return;
  b.onclick = () => {
    const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t;
    localStorage.setItem("theme", t);
    dispatchEvent(new Event("themechange"));
  };
});
