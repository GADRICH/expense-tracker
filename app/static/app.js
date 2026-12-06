const dlg = document.getElementById("dlg");
const $ = (id) => document.getElementById(id);

// greeting from the visitor's own clock
const gr = $("greeting");
if (gr) {
  const h = new Date().getHours();
  const t =
    h < 5
      ? "Good night"
      : h < 12
        ? "Good morning"
        : h < 17
          ? "Good afternoon"
          : "Good evening";
  gr.textContent = `${t}, ${gr.dataset.name}`;
}

function openForm(e = {}) {
  $("dt").textContent = e.id ? "Edit expense" : "Add expense";
  for (const k of ["id", "amount", "category", "note"])
    $("f-" + k).value = e[k] ?? "";
  $("f-date").value = e.date || dlg.dataset.today;
  dlg.showModal();
  $("f-amount").focus();
}

document.addEventListener("click", (ev) => {
  const el = ev.target.closest("[data-action],.js-edit,[data-cat]");
  if (!el || !dlg) return;
  if (el.dataset.cat) $("f-category").value = el.dataset.cat;
  else if (el.classList.contains("js-edit")) openForm(JSON.parse(el.dataset.e));
  else if (el.dataset.action === "add") openForm();
  else if (el.dataset.action === "close") dlg.close();
});
document.querySelectorAll("dialog").forEach((d) =>
  d.addEventListener("click", (ev) => {
    if (ev.target === d) d.close();
  }),
);

// custom confirmation card (replaces the browser's confirm popup)
const cdlg = $("confirm");
let pending = null;
document.addEventListener("submit", (ev) => {
  const f = ev.target,
    msg = f.dataset.confirm;
  if (!msg || f.dataset.ok === "1") return; // no confirmation needed, or already confirmed
  if (!cdlg) {
    if (!confirm(msg)) ev.preventDefault();
    return;
  }
  ev.preventDefault();
  pending = f;
  $("cf-title").textContent = f.dataset.title || "Are you sure?";
  $("cf-msg").textContent = msg;
  $("cf-yes").textContent = f.dataset.yes || "Delete";
  cdlg.showModal();
  $("cf-no").focus();
});
if (cdlg) {
  $("cf-no").onclick = () => cdlg.close();
  $("cf-yes").onclick = () => {
    const f = pending;
    cdlg.close();
    if (f) {
      f.dataset.ok = "1";
      f.requestSubmit();
    }
  };
  cdlg.addEventListener("close", () => {
    pending = null;
  });
}
document.addEventListener("keydown", (ev) => {
  if (ev.metaKey || ev.ctrlKey || ev.altKey || !dlg || dlg.open || cdlg?.open)
    return;
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) return;
  if (ev.key === "n") {
    ev.preventDefault();
    openForm();
  }
  if (ev.key === "/" && $("q")) {
    ev.preventDefault();
    $("q").focus();
  }
});

// count-up for the hero amount
document.querySelectorAll(".count").forEach((el) => {
  const to = parseFloat(el.dataset.to);
  if (!isFinite(to) || matchMedia("(prefers-reduced-motion: reduce)").matches)
    return;
  const t0 = performance.now(),
    fmt = (n) =>
      "\u20a6" +
      n.toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      });
  const step = (t) => {
    const p = Math.min((t - t0) / 900, 1);
    el.textContent = fmt(to * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
});

let charts = [];
function draw() {
  const data = $("chart-data");
  if (!data || !$("c1") || !window.Chart) return;
  const D = JSON.parse(data.textContent);
  charts.forEach((c) => c.destroy());
  charts = [];
  const css = getComputedStyle(document.documentElement),
    g = (n) => css.getPropertyValue(n).trim();
  Chart.defaults.color = g("--mut");
  Chart.defaults.font.family = "Manrope,system-ui";
  Chart.defaults.font.weight = 600;
  Chart.defaults.borderColor = g("--line");
  const red = g("--bad"),
    over = D.state === "over",
    accent = over ? red : g("--ac");
  const money = (v) => "\u20a6" + Number(v).toLocaleString();
  const compact = (v) =>
    "\u20a6" +
    new Intl.NumberFormat("en", {
      notation: "compact",
      maximumFractionDigits: 1,
    }).format(v);
  const tip = {
    backgroundColor: g("--ink"),
    titleColor: g("--bg"),
    bodyColor: g("--bg"),
    padding: 10,
    cornerRadius: 10,
    displayColors: false,
    callbacks: {
      label: (c) =>
        (c.dataset.label ? c.dataset.label + ": " : "") +
        money(c.parsed.y ?? c.parsed),
    },
  };
  const opt = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false }, tooltip: tip },
  };
  const centre = {
    id: "centre",
    afterDraw(c) {
      const { ctx, chartArea: a } = c,
        x = (a.left + a.right) / 2,
        y = (a.top + a.bottom) / 2;
      ctx.save();
      ctx.textAlign = "center";
      ctx.fillStyle = g("--ink");
      ctx.font = "800 20px Manrope";
      ctx.fillText(compact(D.total), x, y + 4);
      ctx.fillStyle = g("--mut");
      ctx.font = "600 12px Manrope";
      ctx.fillText("spent", x, y + 22);
      ctx.restore();
    },
  };
  const grad = (c, from, to) => {
    const a = c.chart.chartArea;
    if (!a) return from;
    const gr = c.chart.ctx.createLinearGradient(0, a.top, 0, a.bottom);
    gr.addColorStop(0, from);
    gr.addColorStop(1, to);
    return gr;
  };
  const last = D.tv.length - 1;
  const hasBudget = D.budget > 0 && D.budget <= Math.max(...D.run, 1) * 2.5;

  charts.push(
    new Chart("c1", {
      type: "doughnut",
      plugins: [centre],
      data: {
        labels: Object.keys(D.cat),
        datasets: [
          {
            data: Object.values(D.cat),
            backgroundColor: D.colors,
            borderColor: g("--sf"),
            borderWidth: 3,
            hoverOffset: 6,
          },
        ],
      },
      options: { ...opt, cutout: "70%" },
    }),
  );

  charts.push(
    new Chart("c2", {
      type: "bar",
      data: {
        labels: D.tl,
        datasets: [
          {
            data: D.tv,
            borderRadius: 8,
            borderSkipped: false,
            backgroundColor: (c) =>
              c.dataIndex === last
                ? grad(c, accent, accent + "99")
                : g("--acs"),
          },
        ],
      },
      options: {
        ...opt,
        scales: {
          y: { border: { display: false }, ticks: { callback: compact } },
          x: { grid: { display: false } },
        },
      },
    }),
  );

  const lines = [
    {
      data: D.run,
      borderColor: g("--ac"),
      borderWidth: 3,
      fill: true,
      tension: 0.3,
      pointRadius: D.run.length < 3 ? 4 : 0,
      pointHoverRadius: 5,
      segment: {
        borderColor: (c) =>
          D.budget > 0 && c.p1.parsed.y > D.budget ? red : g("--ac"),
      },
      backgroundColor: (c) => grad(c, accent + "55", accent + "00"),
    },
  ];
  if (hasBudget)
    lines.push({
      label: "Budget",
      data: D.run.map(() => D.budget),
      borderColor: red,
      borderDash: [6, 6],
      borderWidth: 1.5,
      pointRadius: 0,
      fill: false,
    });
  charts.push(
    new Chart("c3", {
      type: "line",
      data: { labels: D.run.map((_, i) => i + 1), datasets: lines },
      options: {
        ...opt,
        interaction: { intersect: false, mode: "index" },
        scales: {
          y: { border: { display: false }, ticks: { callback: compact } },
          x: {
            grid: { display: false },
            title: { display: true, text: "Day of month" },
          },
        },
      },
    }),
  );
}
addEventListener("load", draw);
addEventListener("themechange", draw);
