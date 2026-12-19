(() => {
  const preview = document.querySelector("[data-offer-preview]");
  if (!preview) return;

  const form = preview.closest("form");
  const field = (name) => form.elements.namedItem(name);
  const rateTable = form.querySelector("#rates-group");
  const banner = preview.querySelector("[data-offer-banner]");
  const note = preview.querySelector("[data-offer-note]");
  const example = preview.querySelector("[data-offer-rate]");
  const basePrice = example.querySelector("[data-offer-base]");
  const locale = document.documentElement.lang || "en";
  const formatDate = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeZone: "UTC" });
  const formatAmount = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function getRates() {
    const rates = [];
    for (const row of rateTable?.querySelectorAll("tr.form-row:not(.empty-form)") ?? []) {
      const country = row.querySelector(".field-country select")?.selectedOptions[0];
      const duration = row.querySelector(".field-duration_days input");
      const amount = row.querySelector(".field-amount input");
      if (!country?.dataset.currency || !duration?.value || Number(duration.value) < 1 ||
          !amount?.value || !amount.validity.valid || row.querySelector(".field-archived input")?.checked) continue;
      rates.push({
        country: country.dataset.countryName,
        currency: country.dataset.currency,
        available: country.dataset.marketOpen === "true" && row.querySelector(".field-published input").checked,
        days: Number(duration.value),
        minorUnits: Math.round(Number(amount.value) * 100),
      });
    }
    return rates;
  }

  function renderRate(rate, discount) {
    example.hidden = !rate;
    if (!rate) return;

    const { country, currency, days, minorUnits } = rate;
    // Match MembershipRate.price_at, including half-up rounding and the minimum paid price.
    const discounted = discount && minorUnits
      ? Math.max(1, Math.floor((minorUnits * (100 - discount) + 50) / 100))
      : minorUnits;
    const price = (amount) => `${currency} ${formatAmount.format(amount / 100)}`;
    example.querySelector("[data-offer-market]").textContent = `${country} · ${days} ${days === 1 ? "day" : "days"}`;
    example.querySelector("[data-offer-price]").textContent = price(discounted);
    basePrice.hidden = minorUnits === discounted;
    basePrice.textContent = price(minorUnits);
  }

  function renderPreview() {
    const discount = field("discount_percent");
    const percent = Number(discount.value);
    const hasDiscount = discount.validity.valid && percent > 0;
    const rates = getRates();
    const availableRate = rates.find((rate) => rate.available && rate.minorUnits > 0);
    const sample = availableRate ?? rates.find((rate) => rate.minorUnits > 0) ?? rates[0];
    renderRate(sample, hasDiscount ? percent : 0);
    banner.hidden = !hasDiscount;

    let message;
    if (!hasDiscount) {
      message = discount.validity.valid ? "Enter a discount to preview the offer banner." : "Enter a discount from 0 to 90%.";
      if (!sample) message += " Add a country rate to preview its price.";
    } else {
      const name = field("name").value.trim();
      const title = field("offer_title").value.trim();
      const startDate = field("offer_starts_at_0").value;
      const startTime = field("offer_starts_at_1").value;
      const endDate = field("offer_ends_at_0").value;
      const endTime = field("offer_ends_at_1").value;
      const start = startDate && startTime && `${startDate}T${startTime.length === 5 ? startTime + ":00" : startTime}`;
      const end = endDate && endTime && `${endDate}T${endTime.length === 5 ? endTime + ":00" : endTime}`;
      const hasWindow = start && end && start < end;
      const finishDate = endDate && new Date(`${endDate}T00:00:00Z`);
      const finishTime = endTime.endsWith(":00") && endTime.length > 5 ? endTime.slice(0, 5) : endTime;
      const hasEnded = hasWindow && preview.dataset.zone === "UTC" && Date.parse(`${end}Z`) <= Date.now();

      banner.querySelector("[data-offer-title]").textContent = title || name || "Plan offer";
      banner.querySelector("[data-offer-discount]").textContent = `${percent}% off${title && name ? ` ${name}` : ""}`;
      banner.querySelector("[data-offer-end]").textContent = hasWindow && Number.isFinite(finishDate?.getTime())
        ? `Ends ${formatDate.format(finishDate)}, ${finishTime} ${preview.dataset.zone}`
        : "Check the offer window";

      if (!start || !end) message = "Choose the offer dates and both times.";
      else if (!hasWindow) message = "Choose an end time after the start.";
      else if (hasEnded) message = "This offer window has ended. Choose new dates to run the offer again.";
      else if (preview.dataset.archived === "true") message = "Restore this plan from Trash to make the offer available.";
      else if (!availableRate) message = "Include a paid rate in an open market to make the offer available.";
      else message = "Choose Publish to show this offer on Pricing during its scheduled window.";
    }
    if (note.textContent !== message) note.textContent = message;
  }

  for (const input of form.querySelectorAll(".offer-time input[type='time']")) {
    function openPicker(event) {
      if (typeof input.showPicker !== "function") return;
      try {
        input.showPicker();
        event.preventDefault();
      } catch (error) {
        if (!(error instanceof DOMException)) throw error;
      }
    }
    input.addEventListener("click", openPicker);
    input.addEventListener("keydown", (event) => {
      if (event.altKey && event.key === "ArrowDown") openPicker(event);
    });
  }

  form.addEventListener("input", renderPreview);
  form.addEventListener("change", renderPreview);
  form.addEventListener("formset:added", renderPreview);
  form.addEventListener("formset:removed", renderPreview);
  renderPreview();
  preview.hidden = false;
})();
