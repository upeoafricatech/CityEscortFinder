document.addEventListener("toggle", (event) => {
  if (!event.target.matches("details[data-manual-payment]")) return;
  event.target.querySelector("fieldset").disabled = !event.target.open || !event.target.closest("dialog").open;
}, true);

document.addEventListener("close", (event) => {
  if (!event.target.matches("dialog.profile-step-confirm")) return;
  const details = event.target.querySelector("details[data-manual-payment]");
  if (details) {
    details.open = details.hasAttribute("data-payment-only");
    details.querySelector("fieldset").disabled = true;
  }
}, true);

document.addEventListener("submit", async (event) => {
  const button = event.submitter;
  if (!button?.hasAttribute("data-publish-profile")) return;
  event.preventDefault();
  const error = button.closest(".profile-step-confirm").querySelector('[role="alert"]');
  const data = new FormData(button.form, button);
  error.textContent = "";
  button.disabled = true;
  try {
    const response = await fetch(button.formAction, {
      method: "POST",
      headers: { Accept: "application/json" },
      body: data,
      redirect: "error",
    });
    if (response.status === 400) {
      error.textContent = (await response.json()).error;
      return;
    }
    if (!response.ok) throw new Error("Publication failed");
    const result = await response.json();
    const prefix = data.get("_manage_mode") === "quick" ? "quick-manage" : "manage";
    history.replaceState(null, "", `#${prefix}-${result.profile_id}`);
    window.location.reload();
  } catch {
    error.textContent = "Could not save the action. Try again.";
  } finally {
    button.disabled = false;
  }
});

function focusProfileManagement(row) {
  const panel = row.nextElementSibling.querySelector(".profile-management");
  panel.querySelector("h2").focus({ preventScroll: true });
  panel.scrollIntoView({ block: "nearest" });
}

function sheetWidth() {
  const results = document.querySelector(".model-profile .results");
  return results ? results.clientWidth : window.innerWidth;
}

function sizeProfileDetail(detail) {
  const panel = detail.querySelector(".profile-detail");
  if (panel) panel.style.width = `${sheetWidth()}px`;
}

function closeProfileRows(except) {
  document.querySelectorAll("tr.profile-detail-row:not([hidden])").forEach((detail) => {
    if (detail.previousElementSibling !== except) setProfileRow(detail.previousElementSibling, "");
  });
}

function setProfileRow(row, mode) {
  const existing = row.nextElementSibling;
  let detail = existing?.classList.contains("profile-detail-row") ? existing : null;
  if (!detail) {
    if (!mode) return;
    const template = row.querySelector(".profile-detail-template");
    if (!template) return;
    detail = document.createElement("tr");
    detail.className = "profile-detail-row";
    detail.id = row.querySelector(".profile-toggle").getAttribute("aria-controls");
    const cell = detail.insertCell();
    cell.colSpan = row.cells.length;
    cell.append(template.content.cloneNode(true));
    row.after(detail);
  }
  const expanded = mode === "expanded";
  const modeField = detail.querySelector("[data-manage-mode]");
  modeField.disabled = !mode;
  modeField.value = mode;
  detail.dataset.mode = mode;
  detail.hidden = !mode;
  row.classList.toggle("is-open", expanded);
  row.querySelector(".profile-toggle").setAttribute("aria-expanded", String(expanded));
  row.querySelector(".profile-manage-toggle").setAttribute("aria-expanded", String(Boolean(mode)));
  if (mode) sizeProfileDetail(detail);
  if (!expanded) detail.querySelectorAll("video").forEach((video) => video.pause());
  if (!mode) detail.querySelector("dialog[open]")?.close();
}

function openProfileRow(row, mode) {
  closeProfileRows(row);
  setProfileRow(row, mode);
  const publication = row.querySelector("[data-publication-id]");
  if (publication) refreshProfileManagement(publication);
}

async function refreshProfileManagement(cell) {
  const row = cell.closest("tr");
  const detail = row.nextElementSibling;
  if (!cell.dataset.manageStale || cell.dataset.manageLoading ||
      !detail?.classList.contains("profile-detail-row") || detail.hidden ||
      detail.querySelector("dialog[open]")) return;

  cell.dataset.manageLoading = "true";
  const version = cell.dataset.manageStale;
  try {
    const response = await fetch(cell.dataset.manageUrl, { cache: "no-store" });
    if (!response.ok) return;
    const template = document.createElement("template");
    template.innerHTML = await response.text();
    if (detail.querySelector("dialog[open]") || cell.dataset.manageStale !== version) return;
    const management = template.content.querySelector(".profile-management");
    if (!management) return;
    const oldManagement = detail.querySelector(".profile-management");
    const restoreFocus = oldManagement.contains(document.activeElement);
    management.querySelector("[data-manage-mode]").disabled = detail.hidden;
    management.querySelector("[data-manage-mode]").value = detail.dataset.mode;
    row.querySelector(".profile-detail-template").content.querySelector(".profile-management")
      .replaceWith(management.cloneNode(true));
    oldManagement.replaceWith(management);
    if (restoreFocus) management.querySelector("h2").focus({ preventScroll: true });
    delete cell.dataset.manageStale;
  } catch {
    // A later refresh can recover the controls.
  } finally {
    delete cell.dataset.manageLoading;
  }
}

const publicationCells = [...document.querySelectorAll("[data-publication-id]")];
const secondsPerDay = 86_400;
function tickPublicationCountdowns(now) {
  if (document.hidden) return;
  for (const cell of publicationCells) {
    const countdown = cell.querySelector("[data-publication-countdown]");
    if (!countdown.dateTime) continue;
    const seconds = Math.max(0, Math.ceil((Date.parse(countdown.dateTime) - now) / 1000));
    const units = [Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60];
    countdown.textContent = `${Math.floor(seconds / secondsPerDay)}d ${units.map((value) => String(value).padStart(2, "0")).join(":")}`;
    countdown.dataset.urgent = seconds <= 3 * secondsPerDay;
  }
}

if (publicationCells.length) {
  const url = new URL(publicationCells[0].dataset.statusUrl, window.location.origin);
  publicationCells.forEach((cell) => url.searchParams.append("id", cell.dataset.publicationId));
  let pending = false;
  let revision = 0;
  async function refreshPublicationStatus() {
    if (document.hidden || pending) return;
    pending = true;
    try {
      const response = await fetch(url, { cache: "no-store" });
      if (!response.ok) return;
      const { profiles } = await response.json();
      for (const cell of publicationCells) {
        const state = profiles[cell.dataset.publicationId];
        if (!state) continue;
        const label = cell.querySelector("[data-publication-label]");
        const paused = String(state.paused);
        if (label.textContent !== state.label || cell.dataset.paused !== paused) {
          cell.dataset.manageStale = String(++revision);
        }
        const membership = String(state.membership);
        if (cell.dataset.membership && cell.dataset.membership !== membership) {
          cell.dataset.manageStale = String(++revision);
        }
        cell.dataset.membership = membership;
        label.textContent = state.label;
        cell.dataset.live = String(state.live);
        cell.dataset.paused = paused;
        const countdown = cell.querySelector("[data-publication-countdown]");
        countdown.dateTime = state.ends_at || "";
        countdown.hidden = !state.ends_at;
        if (cell.dataset.manageStale) refreshProfileManagement(cell);
      }
      tickPublicationCountdowns(Date.now());
    } catch {
      // A scheduled poll can retry after a temporary network failure.
    } finally {
      pending = false;
    }
  }
  refreshPublicationStatus();
  document.addEventListener("visibilitychange", refreshPublicationStatus);
  window.addEventListener("focus", refreshPublicationStatus);
  window.setInterval(refreshPublicationStatus, 2_000);
  window.setInterval(() => tickPublicationCountdowns(Date.now()), 1_000);
}

function updateMediaControls(item) {
  const approved = item.dataset.status === "approved";
  const needsPlayback = item.querySelector("video") && !item.dataset.played;
  const busy = item.getAttribute("aria-busy") === "true";
  item.querySelector('[data-review-status="approved"]').disabled =
    busy || approved || Boolean(needsPlayback);
  item.querySelector('[data-review-status="rejected"]').disabled =
    busy || item.dataset.status === "rejected";
  const hint = item.querySelector("[data-play-hint]");
  if (hint) hint.hidden = approved || !needsPlayback;
}

document.addEventListener("timeupdate", (event) => {
  const video = event.target;
  if (!(video instanceof HTMLVideoElement) || video.paused || video.currentTime <= 0) return;
  const item = video.closest(".profile-media-item");
  if (!item || item.dataset.played) return;
  item.dataset.played = "true";
  updateMediaControls(item);
}, true);

async function reviewProfileMedia(button) {
  const item = button.closest(".profile-media-item");
  const detail = item.closest(".profile-detail-row");
  const error = item.querySelector(".profile-media-error");
  const csrfToken = item.closest("form").querySelector('[name="csrfmiddlewaretoken"]').value;
  error.textContent = "";
  item.setAttribute("aria-busy", "true");
  updateMediaControls(item);
  try {
    const response = await fetch(item.dataset.reviewUrl, {
      method: "POST",
      headers: { Accept: "application/json", "X-CSRFToken": csrfToken },
      body: new URLSearchParams({ status: button.dataset.reviewStatus }),
      redirect: "error",
    });
    if (!response.ok) throw new Error("Review could not be saved");
    const result = await response.json();
    item.dataset.status = result.status;
    item.querySelector(".profile-media-status").textContent = result.label;
    const row = detail.previousElementSibling;
    row.querySelector("[data-pending-media]").hidden =
      Boolean(row.querySelector(".profile-new-badge")) ||
      !detail.querySelector('[data-status="pending"]');
  } catch {
    error.textContent = "Could not save the review. Try again.";
  } finally {
    item.removeAttribute("aria-busy");
    updateMediaControls(item);
  }
}

const manageLocation = window.location.hash.match(/^#(quick-manage|manage)-(.+)$/);
const manageProfileId = manageLocation?.[2];
const selectedProfileId = manageProfileId || new URLSearchParams(window.location.search).get("id__exact");
if (selectedProfileId) {
  const selectedToggle = Array.from(document.querySelectorAll(".profile-toggle"))
    .find((button) => button.dataset.profileId === selectedProfileId);
  if (selectedToggle) {
    const row = selectedToggle.closest("tr");
    openProfileRow(row, manageLocation?.[1] === "quick-manage" ? "quick" : "expanded");
    if (manageProfileId) focusProfileManagement(row);
  }
}

document.addEventListener("click", (event) => {
  const review = event.target.closest("[data-review-status]");
  if (review) {
    if (!review.disabled) reviewProfileMedia(review);
    return;
  }
  const toggle = event.target.closest(".profile-toggle");
  if (toggle) {
    const row = toggle.closest("tr");
    if (row.classList.contains("is-open")) setProfileRow(row, "");
    else openProfileRow(row, "expanded");
    return;
  }
  const manage = event.target.closest(".profile-manage-toggle");
  if (manage) {
    const row = manage.closest("tr");
    if (!row.classList.contains("is-open") && manage.getAttribute("aria-expanded") === "true") {
      setProfileRow(row, "");
      return;
    }
    openProfileRow(row, row.classList.contains("is-open") ? "expanded" : "quick");
    focusProfileManagement(row);
    return;
  }
  const confirm = event.target.closest("[data-confirm]");
  if (confirm) {
    const dialog = document.getElementById(confirm.getAttribute("aria-controls"));
    dialog.showModal();
    const payment = dialog.querySelector("[data-payment-only]");
    if (payment) payment.querySelector("fieldset").disabled = false;
    return;
  }
  const cancel = event.target.closest("[data-cancel]");
  if (cancel) {
    cancel.closest("dialog").close();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !event.defaultPrevented && !event.target.closest("dialog[open], .col-filter")) {
    const panel = event.target.closest(".profile-management");
    if (panel) {
      const row = panel.closest(".profile-detail-row").previousElementSibling;
      setProfileRow(row, "");
      row.querySelector(".profile-manage-toggle").focus();
      return;
    }
    closeProfileRows();
  }
});

const profileResults = document.querySelector(".model-profile .results");
if (profileResults) {
  new ResizeObserver(() => {
    profileResults.querySelectorAll("tr.profile-detail-row:not([hidden])").forEach(sizeProfileDetail);
  }).observe(profileResults);
}
