document.querySelectorAll(".fin [data-open]").forEach((button) => {
  button.addEventListener("click", () => document.getElementById(button.dataset.open).showModal());
});

document.querySelectorAll(".fin [data-confirm]").forEach((button) => {
  button.addEventListener("click", (event) => {
    if (button.form.checkValidity() && !window.confirm(button.dataset.confirm)) event.preventDefault();
  });
});
const allReady = document.querySelector("#all-ready");
if (allReady) {
  const boxes = [...document.querySelectorAll("input[name=recipients]:enabled")];
  const preview = document.querySelector("#remind");
  const sync = () => {
    const selected = boxes.filter(box => box.checked);
    allReady.checked = selected.length > 0 && selected.length === boxes.length;
    allReady.indeterminate = selected.length > 0 && selected.length < boxes.length;
    preview.disabled = !selected.length;
    preview.textContent = "Preview reminders (" + selected.length + ")";
    document.querySelector("#recap").textContent = selected.map(box => box.dataset.label).join(", ");
    document.querySelector("#dispatch [name=reviewed]").checked = false;
  };
  allReady.disabled = !boxes.length;
  allReady.addEventListener("change", () => {
    boxes.forEach(box => { box.checked = allReady.checked; });
    sync();
  });
  boxes.forEach(box => box.addEventListener("change", sync));
  sync();
}

const labels = Array.from(document.querySelectorAll(".transactions-table thead th"), cell => cell.textContent);
document.querySelectorAll(".transactions-table tbody tr").forEach(row => {
  Array.from(row.cells).forEach((cell, i) => {
    if (cell.colSpan === 1 && i && i !== labels.length - 1) cell.dataset.label = labels[i];
  });
});
document.querySelectorAll("[data-copy]").forEach(button => {
  button.addEventListener("click", async () => {
    const icon = button.innerHTML;
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      button.textContent = "✓";
    } catch {
      window.prompt("Copy reference", button.dataset.copy);
    }
    setTimeout(() => {button.innerHTML = icon;}, 1500);
  });
});

document.querySelectorAll("[data-clear-range]").forEach(button => {
  button.addEventListener("click", () => {
    const url = new URL(location.href);
    button.form.querySelectorAll("input[type=date]").forEach(input => url.searchParams.delete(input.name));
    url.searchParams.delete("p");
    location.assign(url);
  });
});
