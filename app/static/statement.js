document.addEventListener(
  "click",
  (ev) => {
    if (ev.target.closest("[data-print]")) {
      ev.preventDefault();
      window.print();
    }
  },
  true,
);
