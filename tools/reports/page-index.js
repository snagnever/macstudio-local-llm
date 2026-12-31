// The two filters of the index: a row stays when the text and the category match.
(() => {
  const input = document.querySelector(".filters input"), buttons = [...document.querySelectorAll("[data-filter]")];
  const rows = [...document.querySelectorAll(".row")];
  let category = "";
  function apply() {
    const words = input.value.trim().toLowerCase().split(/\s+/);
    for (const row of rows) {
      const text = `${row.textContent} ${row.getAttribute("href")}`.toLowerCase();
      row.hidden = (category !== "" && row.dataset.cat !== category) || !words.every(w => text.includes(w));
    }
    for (const part of document.querySelectorAll(".index section")) part.hidden = !part.querySelector(".row:not([hidden])");
    document.getElementById("none").hidden = rows.some(row => !row.hidden);
  }
  input.addEventListener("input", apply);
  for (const button of buttons) button.addEventListener("click", () => {
    category = button.dataset.filter;
    for (const b of buttons) b.setAttribute("aria-pressed", b === button);
    apply();
  });
  apply();
})();
