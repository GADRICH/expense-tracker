(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // headline: split into words so they can rise in one by one
  const h = document.querySelector("[data-split]");
  if (h && !reduce) {
    const words = h.textContent.trim().split(/\s+/);
    h.textContent = "";
    words.forEach((w, i) => {
      const s = document.createElement("span");
      s.className = "w";
      s.style.setProperty("--i", i);
      s.textContent = w;
      h.append(s, i < words.length - 1 ? " " : "");
    });
  }

  // ledger total counts up
  const num = document.querySelector(".lg-count");
  if (num && !reduce) {
    const to = parseFloat(num.dataset.to),
      t0 = performance.now() + 400,
      dur = 1500;
    const fmt = (n) =>
      "\u20a6" +
      n.toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      });
    num.textContent = fmt(0);
    const step = (t) => {
      const p = Math.min(Math.max((t - t0) / dur, 0), 1);
      num.textContent = fmt(to * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // reveal sections as they scroll into view
  const items = document.querySelectorAll("[data-reveal]");
  if (reduce || !("IntersectionObserver" in window)) {
    items.forEach((el) => el.classList.add("in"));
  } else {
    const io = new IntersectionObserver(
      (entries) =>
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add("in");
            io.unobserve(e.target);
          }
        }),
      { threshold: 0.15, rootMargin: "0px 0px -6% 0px" },
    );
    items.forEach((el) => io.observe(el));
  }

  // gentle tilt on the ledger card (mouse devices only)
  const wrap = document.querySelector(".ledger-wrap");
  if (
    wrap &&
    !reduce &&
    matchMedia("(hover: hover) and (pointer: fine)").matches
  ) {
    const card = wrap.querySelector(".ledger");
    wrap.addEventListener("pointermove", (e) => {
      const r = wrap.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5,
        y = (e.clientY - r.top) / r.height - 0.5;
      card.style.setProperty("--ry", (x * 7).toFixed(2) + "deg");
      card.style.setProperty("--rx", (-y * 7).toFixed(2) + "deg");
    });
    wrap.addEventListener("pointerleave", () => {
      card.style.setProperty("--rx", "0deg");
      card.style.setProperty("--ry", "0deg");
    });
  }
})();
