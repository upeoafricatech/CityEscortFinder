// Keep menu inputs outside Django's bulk action forms and table layout.
document.querySelectorAll(".console-menu").forEach(menu => {
  document.body.append(menu);
  const search = menu.querySelector(".column-search");
  if (search) {
    const input = search.querySelector("input");
    const submit = () => {
      const url = new URL(location.href);
      const value = input.value.trim();
      if (value) url.searchParams.set("q", value);
      else url.searchParams.delete("q");
      for (const key of ["p", "page", "profiles", "accounts", "before", "after"]) url.searchParams.delete(key);
      location.assign(url);
    };
    search.querySelector("button").addEventListener("click", submit);
    input.addEventListener("keydown", event => {
      if (event.key === "Enter" && !event.isComposing) {
        event.preventDefault();
        submit();
      }
    });
  }
  menu.querySelectorAll(".choice-search").forEach(input => {
    input.addEventListener("input", () => {
      const term = input.value.trim().toLowerCase();
      for (const link of input.nextElementSibling.children) {
        link.hidden = !link.textContent.toLowerCase().includes(term);
      }
    });
  });
});

// Top-layer menus stay visible outside the scrolling table, including on empty results.
document.querySelectorAll(".transactions-table [popovertarget], .console-columns [popovertarget]").forEach(trigger => {
  const menu = trigger.popoverTargetElement;
  if (!menu) return;
  const position = () => {
    const box = trigger.getBoundingClientRect();
    const left = Math.max(8, Math.min(box.left, innerWidth - menu.offsetWidth - 12));
    const below = innerHeight - box.bottom - 12;
    const above = box.top - 12;
    if (box.bottom < 0 || box.top > innerHeight || box.right < 0 || box.left > innerWidth) {
      menu.hidePopover();
      return;
    }
    const flip = below < menu.scrollHeight && above > below;
    menu.style.maxHeight = Math.max(100, flip ? above : below) + "px";
    menu.style.left = left + "px";
    menu.style.top = (flip ? box.top - menu.offsetHeight - 4 : box.bottom + 4) + "px";
  };
  trigger.addEventListener("click", () => {
    if (menu.matches(":popover-open")) return;
    requestAnimationFrame(() => {
      if (!menu.matches(":popover-open")) return;
      position();
      const controller = new AbortController();
      const options = {signal: controller.signal, capture: true};
      window.addEventListener("resize", position, options);
      window.addEventListener("scroll", position, options);
      menu.addEventListener("beforetoggle", () => controller.abort(), {once: true});
    });
  });
});

// Leave detail rows intact when compact tables switch to cards.
document.querySelectorAll("thead.console-columns").forEach(head => {
  const table = head.closest("table");
  table.classList.add("console-grid");
  const labels = Array.from(head.rows[0].cells, cell => cell.textContent.trim());
  for (const row of table.tBodies[0]?.rows || []) {
    if (row.cells.length !== labels.length) continue;
    row.classList.add("console-row");
    Array.from(row.cells).forEach((cell, i) => {
      if (i && labels[i] && !["Actions", "Manage"].includes(labels[i])) cell.dataset.heading = labels[i];
    });
  }
});
