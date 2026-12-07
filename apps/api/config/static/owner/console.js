function filterOwnerNav(input) {
  const query = input.value.trim().toLowerCase();
  const nav = document.querySelector("#nav-sidebar .owner-nav");
  if (!nav) return;
  const overview = nav.querySelector(":scope > a");
  if (overview) overview.hidden = Boolean(query) && !overview.textContent.toLowerCase().includes(query);
  nav.querySelectorAll("section").forEach((section) => {
    let visible = 0;
    section.querySelectorAll("li").forEach((item) => {
      const show = !query || item.textContent.toLowerCase().includes(query);
      item.hidden = !show;
      if (show) visible += 1;
    });
    section.hidden = visible === 0;
  });
  input.classList.remove("no-results");
}

function setOwnerTheme(mode) {
  document.documentElement.dataset.theme = mode;
  localStorage.setItem("theme", mode);
  const toggle = document.getElementById("theme-toggle");
  if (toggle) {
    toggle.setAttribute("aria-label", mode === "dark" ? "Switch to light theme" : "Switch to dark theme");
  }
}

const navFilter = document.getElementById("nav-filter");
if (navFilter) {
  navFilter.addEventListener("input", () => filterOwnerNav(navFilter));
  filterOwnerNav(navFilter);
}

document.getElementById("theme-toggle")?.addEventListener("click", () => {
  setOwnerTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});
setOwnerTheme(localStorage.getItem("theme") || "light");

document.addEventListener("click", (event) => {
  document.querySelectorAll("details.owner-pop[open], details.card-menu[open]").forEach((panel) => {
    if (!panel.contains(event.target)) panel.open = false;
  });
});

function setSidebar(mode) {
  document.documentElement.dataset.sidebar = mode;
  localStorage.setItem("owner.sidebar", mode);
  const collapsed = mode === "rail";
  const toggle = document.getElementById("sidebar-toggle");
  const pin = document.getElementById("sidebar-pin");
  if (toggle) {
    toggle.setAttribute("aria-pressed", collapsed ? "true" : "false");
    toggle.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
  }
  if (pin) pin.setAttribute("aria-label", collapsed ? "Keep sidebar open" : "Collapse sidebar");
}

document.getElementById("main")?.classList.add("shifted");
document.getElementById("sidebar-toggle")?.addEventListener("click", () => {
  setSidebar(document.documentElement.dataset.sidebar === "rail" ? "full" : "rail");
});
document.getElementById("sidebar-pin")?.addEventListener("click", () => {
  setSidebar(document.documentElement.dataset.sidebar === "rail" ? "full" : "rail");
});
setSidebar(localStorage.getItem("owner.sidebar") || "full");

const mobileMenu = document.getElementById("owner-mobile-menu");
const mobileDrawer = document.getElementById("owner-mobile-drawer");
const ownerSidebar = document.getElementById("nav-sidebar");
if (mobileMenu && mobileDrawer && ownerSidebar) {
  const mobileViewport = window.matchMedia("(max-width: 767px)");
  mobileMenu.addEventListener("click", () => {
    mobileDrawer.append(ownerSidebar);
    mobileDrawer.showModal();
    mobileMenu.setAttribute("aria-expanded", "true");
  });
  document.getElementById("owner-mobile-close").addEventListener("click", () => mobileDrawer.close());
  mobileDrawer.addEventListener("click", (event) => {
    if (event.target === mobileDrawer) mobileDrawer.close();
  });
  mobileDrawer.addEventListener("close", () => {
    mobileDrawer.before(ownerSidebar);
    mobileMenu.setAttribute("aria-expanded", "false");
    if (mobileViewport.matches) mobileMenu.focus({ preventScroll: true });
  });
  mobileViewport.addEventListener("change", () => {
    if (!mobileViewport.matches && mobileDrawer.open) mobileDrawer.close();
  });
}

const searchWrap = document.querySelector(".owner-search-wrap");
const searchResults = document.getElementById("owner-search-results");
if (navFilter && searchWrap && searchResults) {
  const destinations = [];
  document.querySelectorAll("#nav-sidebar .owner-nav a").forEach((link) => {
    const label = link.querySelector(".owner-label")?.textContent.trim();
    const group = link.closest("section")?.querySelector("h2")?.textContent.trim() || "Overview";
    if (link.classList.contains("owner-nav-add")) {
      const name = link.getAttribute("aria-label") || "";
      if (name) destinations.push({ label: name, group, href: link.href });
      return;
    }
    if (label) destinations.push({ label, group, href: link.href });
  });
  let active = 0;
  const showResults = (matches) => {
    searchResults.replaceChildren();
    if (!navFilter.value.trim()) {
      searchResults.hidden = true;
      searchWrap.querySelector(".owner-search")?.classList.remove("has-query");
      return;
    }
    searchWrap.querySelector(".owner-search")?.classList.add("has-query");
    if (!matches.length) {
      const empty = document.createElement("p");
      empty.textContent = "No matches";
      searchResults.append(empty);
    }
    matches.forEach((item, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "option");
      const name = document.createElement("span");
      name.textContent = item.label;
      const group = document.createElement("small");
      group.textContent = item.group;
      button.append(name, group);
      if (index === active) button.classList.add("is-active");
      button.addEventListener("click", () => { window.location.href = item.href; });
      searchResults.append(button);
    });
    searchResults.hidden = false;
  };
  const matchesFor = () => {
    const query = navFilter.value.trim().toLowerCase();
    return destinations.filter((item) => `${item.label} ${item.group}`.toLowerCase().includes(query));
  };
  navFilter.addEventListener("input", () => {
    active = 0;
    showResults(matchesFor());
  });
  navFilter.addEventListener("keydown", (event) => {
    const matches = matchesFor();
    if (event.key === "ArrowDown") {
      event.preventDefault();
      active = Math.min(active + 1, Math.max(matches.length - 1, 0));
      showResults(matches);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      active = Math.max(active - 1, 0);
      showResults(matches);
    } else if (event.key === "Enter" && matches[active]) {
      event.preventDefault();
      window.location.href = matches[active].href;
    } else if (event.key === "Escape") {
      navFilter.value = "";
      filterOwnerNav(navFilter);
      showResults([]);
    }
  });
  document.addEventListener("click", (event) => {
    if (!searchWrap.contains(event.target)) searchResults.hidden = true;
  });
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      navFilter.focus();
    }
  });
  if (navFilter.value.trim()) searchWrap.querySelector(".owner-search")?.classList.add("has-query");
}

document.querySelectorAll(".rate-switch").forEach((switcher) => {
  const card = switcher.closest(".kpi");
  const figure = card?.querySelector("[data-rate-figure]");
  if (!card || !figure) return;
  switcher.querySelectorAll("[data-rate]").forEach((button) => {
    button.addEventListener("click", () => {
      switcher.querySelectorAll("[data-rate]").forEach((item) => {
        item.setAttribute("aria-selected", item === button ? "true" : "false");
      });
      figure.textContent = card.dataset[button.dataset.rate] || "";
    });
  });
});

const monthField = document.querySelector(".month-field");
if (monthField) {
  const pop = monthField.querySelector(".month-pop");
  const days = monthField.querySelector(".cal-days");
  const monthSelect = monthField.querySelector("[data-cal='month']");
  const yearInput = monthField.querySelector("[data-cal='year']");
  const monthInput = monthField.querySelector("#overview-month");
  const startInput = monthField.querySelector("[name='start']");
  const endInput = monthField.querySelector("[name='end']");
  const label = monthField.querySelector(".month-label");
  const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const parseISO = (value) => {
    const [year, month, day] = value.split("-").map(Number);
    return new Date(year, month - 1, day);
  };
  const iso = (date) => {
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${date.getFullYear()}-${month}-${day}`;
  };
  const sameDay = (left, right) => left && right && left.getFullYear() === right.getFullYear() && left.getMonth() === right.getMonth() && left.getDate() === right.getDate();
  const min = parseISO(monthField.dataset.min);
  const today = parseISO(monthField.dataset.today);
  let rangeStart = parseISO(monthField.dataset.start);
  let rangeEnd = parseISO(monthField.dataset.end);
  let draft = null;
  let hover = null;
  let view = new Date(rangeStart.getFullYear(), rangeStart.getMonth(), 1);
  months.forEach((name, index) => {
    const option = document.createElement("option");
    option.value = String(index);
    option.textContent = name;
    monthSelect.append(option);
  });
  const clampView = (next) => {
    const earliest = new Date(min.getFullYear(), min.getMonth(), 1);
    const latest = new Date(today.getFullYear(), today.getMonth(), 1);
    if (next < earliest) return earliest;
    if (next > latest) return latest;
    return next;
  };
  const selection = () => {
    if (!draft) return [rangeStart, rangeEnd];
    if (!hover) return [draft, null];
    return draft <= hover ? [draft, hover] : [hover, draft];
  };
  let drawn = "";
  const latestDay = new Date(today.getFullYear(), today.getMonth() + 1, 0);
  const applyRange = () => {
    const [from, to] = selection();
    days.querySelectorAll(".cal-day").forEach((button) => {
      const day = parseISO(button.dataset.date);
      button.classList.toggle("is-start", Boolean(from && sameDay(day, from)));
      button.classList.toggle("is-end", Boolean(to && sameDay(day, to)));
      button.classList.toggle("is-range", Boolean(from && to && day > from && day < to));
    });
  };
  const renderMonth = () => {
    view = clampView(view);
    const key = `${view.getFullYear()}-${view.getMonth()}`;
    monthSelect.value = String(view.getMonth());
    yearInput.value = String(view.getFullYear());
    monthField.querySelector("[data-cal='prev']").disabled = view.getFullYear() === min.getFullYear() && view.getMonth() === min.getMonth();
    monthField.querySelector("[data-cal='next']").disabled = view.getFullYear() === today.getFullYear() && view.getMonth() === today.getMonth();
    if (drawn !== key) {
      drawn = key;
      days.replaceChildren();
      const cursor = new Date(view.getFullYear(), view.getMonth(), 1 - view.getDay());
      for (let index = 0; index < 42; index += 1) {
        const day = new Date(cursor);
        const button = document.createElement("button");
        button.type = "button";
        button.className = "cal-day";
        button.dataset.date = iso(day);
        button.textContent = String(day.getDate());
        const disabled = day < min || day > latestDay;
        button.classList.toggle("is-out", day.getMonth() !== view.getMonth());
        button.classList.toggle("is-disabled", disabled);
        button.disabled = disabled;
        days.append(button);
        cursor.setDate(cursor.getDate() + 1);
      }
    }
    applyRange();
  };
  const open = (show) => {
    pop.hidden = !show;
    monthField.querySelectorAll(".month-label, .month-cal").forEach((button) => {
      button.setAttribute("aria-expanded", show ? "true" : "false");
    });
    if (show) {
      draft = null;
      hover = null;
      view = new Date(rangeStart.getFullYear(), rangeStart.getMonth(), 1);
      drawn = "";
      renderMonth();
    }
  };
  const choose = (day) => {
    if (day > today && !draft) return;
    if (!draft) {
      draft = day;
      hover = day;
      const nextView = new Date(day.getFullYear(), day.getMonth(), 1);
      if (nextView.getTime() !== view.getTime()) view = nextView;
      renderMonth();
      return;
    }
    let [from, to] = draft <= day ? [draft, day] : [day, draft];
    if (from > today) return;
    const last = new Date(from.getFullYear(), from.getMonth() + 1, 0);
    const fullMonth = from.getDate() === 1 && to.getDate() === last.getDate() && from.getMonth() === to.getMonth() && from.getFullYear() === to.getFullYear();
    if (to > today && !fullMonth) to = today;
    const formatDay = (date) => date.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }).replace(/(\d{2}) (\w{3}) (\d{4})/, "$1 $2, $3");
    monthInput.value = `${to.getFullYear()}-${String(to.getMonth() + 1).padStart(2, "0")}`;
    startInput.disabled = fullMonth;
    endInput.disabled = fullMonth;
    startInput.value = iso(from);
    endInput.value = iso(to);
    label.textContent = `${formatDay(from)} to ${formatDay(to)}`;
    monthInput.form.requestSubmit();
  };
  monthField.querySelector(".month-label").addEventListener("click", () => open(pop.hidden));
  monthField.querySelector(".month-cal").addEventListener("click", () => open(pop.hidden));
  days.addEventListener("mouseover", (event) => {
    const button = event.target.closest(".cal-day");
    if (!draft || !button || button.disabled) return;
    const day = parseISO(button.dataset.date);
    if (hover && sameDay(hover, day)) return;
    hover = day;
    applyRange();
  });
  days.addEventListener("click", (event) => {
    const button = event.target.closest(".cal-day");
    if (!button || button.disabled) return;
    choose(parseISO(button.dataset.date));
  });
  monthField.querySelector("[data-cal='prev']").addEventListener("click", () => {
    view = new Date(view.getFullYear(), view.getMonth() - 1, 1);
    renderMonth();
  });
  monthField.querySelector("[data-cal='next']").addEventListener("click", () => {
    view = new Date(view.getFullYear(), view.getMonth() + 1, 1);
    renderMonth();
  });
  monthSelect.addEventListener("change", () => {
    view = new Date(view.getFullYear(), Number(monthSelect.value), 1);
    renderMonth();
  });
  yearInput.addEventListener("change", () => {
    const year = Number(yearInput.value);
    if (year) view = new Date(year, view.getMonth(), 1);
    renderMonth();
  });
  document.addEventListener("click", (event) => {
    if (!monthField.contains(event.target)) open(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") open(false);
  });
  renderMonth();
}

document.querySelectorAll(".col-filter").forEach((filter) => {
  const button = filter.querySelector("button");
  const menu = filter.querySelector("ul");
  if (!button || !menu) return;
  const escortFilter = button.hasAttribute("aria-controls");
  const close = () => {
    menu.hidden = true;
    button.setAttribute("aria-expanded", "false");
  };
  const positionMenu = () => {
    if (menu.hidden) return;
    const rect = button.getBoundingClientRect();
    const width = menu.offsetWidth;
    const left = Math.max(8, Math.min(escortFilter ? rect.right - width : rect.left, window.innerWidth - width - 8));
    const top = escortFilter && rect.bottom + menu.offsetHeight + 8 > window.innerHeight
      ? Math.max(8, rect.top - menu.offsetHeight - 4)
      : rect.bottom + 4;
    menu.style.position = "fixed";
    menu.style.top = `${top}px`;
    menu.style.left = `${left}px`;
  };
  const open = () => {
    document.querySelectorAll(".col-filter ul").forEach((other) => {
      if (other !== menu) other.hidden = true;
    });
    document.querySelectorAll(".col-filter button").forEach((other) => {
      if (other !== button) other.setAttribute("aria-expanded", "false");
    });
    menu.hidden = false;
    positionMenu();
    button.setAttribute("aria-expanded", "true");
    if (escortFilter) {
      const choice = menu.querySelector('a[aria-current="true"]') ?? menu.querySelector("a");
      choice?.focus({ preventScroll: true });
    }
  };
  button.addEventListener("click", () => {
    if (menu.hidden) open();
    else close();
  });
  document.addEventListener("click", (event) => {
    if (!filter.contains(event.target)) close();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || menu.hidden) return;
    close();
    if (escortFilter) {
      event.preventDefault();
      button.focus({ preventScroll: true });
    }
  });
  if (escortFilter) {
    filter.addEventListener("focusout", (event) => {
      if (!filter.contains(event.relatedTarget)) close();
    });
    window.addEventListener("scroll", positionMenu, { passive: true });
    filter.closest(".results")?.addEventListener("scroll", positionMenu, { passive: true });
  }
  window.addEventListener("resize", close);
});
