document.querySelectorAll(".profile-expand").forEach((button) => {
  const row = button.closest("tr");
  const template = row.querySelector(".profile-details-template");
  const detail = document.createElement("tr");
  detail.className = "profile-detail-row";
  detail.id = button.getAttribute("aria-controls");
  detail.hidden = true;
  const cell = detail.insertCell();
  cell.colSpan = row.cells.length;
  row.after(detail);

  button.addEventListener("click", () => {
    const expanded = detail.hidden;
    if (expanded && !cell.firstChild) cell.append(template.content.cloneNode(true));
    if (!expanded) cell.querySelectorAll("video").forEach((video) => video.pause());
    detail.hidden = !expanded;
    button.setAttribute("aria-expanded", String(expanded));
    row.classList.toggle("profile-row-open", expanded);
  });
});
