document.querySelectorAll("[data-range-calendar]").forEach((monthField) => {
  const pop = monthField.querySelector(".month-pop");
  const days = monthField.querySelector(".cal-days");
  const monthSelect = monthField.querySelector("[data-cal='month']");
  const yearInput = monthField.querySelector("[data-cal='year']");
  const overviewMonth = monthField.querySelector("#overview-month");
  const form = monthField.closest("form");
  const scheduling = !overviewMonth;
  const startInput = scheduling ? form.querySelector("[name='offer_starts_at_0']") : monthField.querySelector("[name='start']");
  const endInput = scheduling ? form.querySelector("[name='offer_ends_at_0']") : monthField.querySelector("[name='end']");
  if (!startInput || !endInput) return;
  const triggers = monthField.querySelectorAll(".month-label, .month-cal");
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
  const today = parseISO(monthField.dataset.today || iso(new Date()));
  const min = parseISO(monthField.dataset.min || "2000-01-01");
  const maxMonth = scheduling ? parseISO("9998-12-01") : today;
  let rangeStart = startInput.value ? parseISO(startInput.value) : null;
  let rangeEnd = endInput.value ? parseISO(endInput.value) : null;
  const formatDay = (date) => date.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
  const updateLabel = () => {
    if (!scheduling) return;
    label.textContent = rangeStart && rangeEnd
      ? `${formatDay(rangeStart)} to ${formatDay(rangeEnd)}`
      : "Choose offer dates";
  };
  let draft = null;
  let hover = null;
  const firstMonth = (date) => new Date(date.getFullYear(), date.getMonth(), 1);
  let view = firstMonth(rangeStart || today);
  let opener = null;
  months.forEach((name, index) => {
    const option = document.createElement("option");
    option.value = String(index);
    option.textContent = name;
    monthSelect.append(option);
  });
  const clampView = (next) => {
    const earliest = new Date(min.getFullYear(), min.getMonth(), 1);
    const latest = firstMonth(maxMonth);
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
  const latestDay = new Date(maxMonth.getFullYear(), maxMonth.getMonth() + 1, 0);
  const applyRange = () => {
    const [from, to] = selection();
    days.querySelectorAll(".cal-day").forEach((button) => {
      const day = parseISO(button.dataset.date);
      button.classList.toggle("is-start", Boolean(from && sameDay(day, from)));
      button.classList.toggle("is-end", Boolean(to && sameDay(day, to)));
      button.classList.toggle("is-range", Boolean(from && to && day > from && day < to));
      button.setAttribute("aria-pressed", String(Boolean(sameDay(day, from) || sameDay(day, to))));
    });
  };
  const renderMonth = () => {
    view = clampView(view);
    const key = `${view.getFullYear()}-${view.getMonth()}`;
    monthSelect.value = String(view.getMonth());
    yearInput.value = String(view.getFullYear());
    monthField.querySelector("[data-cal='prev']").disabled = view.getFullYear() === min.getFullYear() && view.getMonth() === min.getMonth();
    monthField.querySelector("[data-cal='next']").disabled = view.getFullYear() === maxMonth.getFullYear() && view.getMonth() === maxMonth.getMonth();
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
        button.setAttribute("aria-label", formatDay(day));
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
    triggers.forEach((button) => {
      button.setAttribute("aria-expanded", show ? "true" : "false");
    });
    if (show) {
      draft = null;
      hover = null;
      view = firstMonth(rangeStart || today);
      drawn = "";
      renderMonth();
      (days.querySelector("[aria-pressed='true']:enabled") || days.querySelector(".cal-day:not(.is-out):enabled"))?.focus({ preventScroll: true });
    }
  };
  const choose = (day) => {
    if (!scheduling && day > today && !draft) return;
    if (!draft) {
      draft = day;
      hover = day;
      view = firstMonth(day);
      renderMonth();
      days.querySelector(`[data-date="${iso(day)}"]`)?.focus({ preventScroll: true });
      return;
    }
    let [from, to] = draft <= day ? [draft, day] : [day, draft];
    if (scheduling) {
      rangeStart = from;
      rangeEnd = to;
      startInput.value = iso(from);
      endInput.value = iso(to);
      endInput.dispatchEvent(new Event("change", { bubbles: true }));
      updateLabel();
      open(false);
      opener?.focus();
      return;
    }
    if (from > today) return;
    const last = new Date(from.getFullYear(), from.getMonth() + 1, 0);
    const fullMonth = from.getDate() === 1 && to.getDate() === last.getDate() && from.getMonth() === to.getMonth() && from.getFullYear() === to.getFullYear();
    if (to > today && !fullMonth) to = today;
    overviewMonth.value = `${to.getFullYear()}-${String(to.getMonth() + 1).padStart(2, "0")}`;
    startInput.disabled = fullMonth;
    endInput.disabled = fullMonth;
    startInput.value = iso(from);
    endInput.value = iso(to);
    label.textContent = `${formatDay(from)} to ${formatDay(to)}`;
    form.requestSubmit();
  };
  triggers.forEach((trigger) => trigger.addEventListener("click", () => {
    opener = trigger;
    open(pop.hidden);
  }));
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
    if (event.key === "Escape" && !pop.hidden) {
      open(false);
      opener?.focus();
    }
  });
  if (scheduling) {
    monthField.hidden = false;
    updateLabel();
    monthField.querySelector("[data-clear-range]").addEventListener("click", () => {
      startInput.value = endInput.value = "";
      form.querySelectorAll("[name='offer_starts_at_1'], [name='offer_ends_at_1']").forEach((input) => { input.value = ""; });
      endInput.dispatchEvent(new Event("change", { bubbles: true }));
      rangeStart = rangeEnd = null;
      updateLabel();
      open(false);
      opener?.focus();
    });
  }
});
