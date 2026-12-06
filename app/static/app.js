const dlg = document.getElementById("dlg");
const $ = (id) => document.getElementById(id);

function openForm(e = {}) {
  $("dt").textContent = e.id ? "Edit expense" : "Add expense";
  for (const k of ["id", "amount", "category", "note"]) $("f-" + k).value = e[k] ?? "";
  $("f-date").value = e.date || dlg.dataset.today;
  dlg.showModal();
}

document.addEventListener("click", (ev) => {
  const el = ev.target.closest("[data-action],.js-edit");
  if (!el || !dlg) return;
  if (el.classList.contains("js-edit")) openForm(JSON.parse(el.dataset.e));
  else if (el.dataset.action === "add") openForm();
  else if (el.dataset.action === "close") dlg.close();
});
document.addEventListener("submit", (ev) => {
  const msg = ev.target.dataset.confirm;
  if (msg && !confirm(msg)) ev.preventDefault();
});
document.querySelectorAll("[data-autosubmit]").forEach((s) => s.addEventListener("change", () => s.form.submit()));

let charts = [];
function draw() {
  const data = $("chart-data");
  if (!data || !window.Chart) return;
  const D = JSON.parse(data.textContent);
  charts.forEach((c) => c.destroy());
  charts = [];
  const css = getComputedStyle(document.documentElement), g = (n) => css.getPropertyValue(n).trim();
  Chart.defaults.color = g("--mut");
  Chart.defaults.font.family = "Manrope,system-ui";
  Chart.defaults.borderColor = g("--line");
  const pal = ["#1B7F5C", "#D9822B", "#3B6FB6", "#B5476B", "#7A8F2A", "#6C5BA8", "#2A9BA8", "#A0662E"];
  const money = (v) => "\u20a6" + Number(v).toLocaleString();
  const k = (v) => "\u20a6" + v / 1000 + "k";
  const opt = { responsive: true, maintainAspectRatio: false,
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => " " + money(c.parsed.y ?? c.parsed) } } } };
  charts.push(new Chart("c1", { type: "doughnut",
    data: { labels: Object.keys(D.cat), datasets: [{ data: Object.values(D.cat), backgroundColor: pal, borderColor: g("--sf"), borderWidth: 3 }] },
    options: { ...opt, cutout: "62%", plugins: { ...opt.plugins, legend: { display: true, position: "right" } } } }));
  charts.push(new Chart("c2", { type: "bar",
    data: { labels: D.tl, datasets: [{ data: D.tv, backgroundColor: g("--ac"), borderRadius: 6 }] },
    options: { ...opt, scales: { y: { ticks: { callback: k } }, x: { grid: { display: false } } } } }));
  charts.push(new Chart("c3", { type: "line",
    data: { labels: D.run.map((_, i) => i + 1), datasets: [{ data: D.run, borderColor: g("--ac"), backgroundColor: g("--acs"), fill: true, pointRadius: 0, tension: 0.25 }] },
    options: { ...opt, scales: { y: { ticks: { callback: k } }, x: { grid: { display: false }, title: { display: true, text: "Day of month" } } } } }));
}
addEventListener("load", draw);
addEventListener("themechange", draw);
