(() => {
  const source = document.querySelector("#membershipplan_form textarea[name='features']");
  if (!source) return;
  const list = document.createElement("div");
  list.className = "plan-features";
  const add = document.createElement("button");
  add.type = "button";
  add.textContent = "+ Add feature";
  add.className = "plan-add-feature";
  const inputs = () => [...list.querySelectorAll("input")];
  function sync() {
    const fields = inputs();
    source.value = fields.map((input) => input.value.trim()).filter(Boolean).join("\n");
    fields.forEach((input, index) => {
      input.setAttribute("aria-label", `Feature ${index + 1}`);
      input.nextElementSibling.setAttribute("aria-label", `Remove feature ${index + 1}`);
    });
    add.disabled = fields.length >= 12;
  }
  function addRow(value) {
    const row = document.createElement("div");
    const input = document.createElement("input");
    input.type = "text";
    input.value = value;
    input.maxLength = 160;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.addEventListener("click", () => {
      const next = row.nextElementSibling || row.previousElementSibling;
      row.remove();
      sync();
      (next?.querySelector("input") || add).focus();
    });
    row.append(input, remove);
    list.append(row);
    return input;
  }
  for (const value of source.value.split(/\r?\n/).filter(Boolean)) addRow(value);
  add.addEventListener("click", () => {
    addRow("").focus();
    sync();
  });
  list.addEventListener("input", sync);
  source.form.addEventListener("submit", sync);
  source.after(list, add);
  source.hidden = true;
  const label = document.querySelector(`label[for="${source.id}"]`);
  label?.removeAttribute("for");
  list.setAttribute("role", "group");
  list.setAttribute("aria-label", "Plan features");
  const help = document.getElementById(source.getAttribute("aria-describedby"));
  if (help) help.textContent = "Up to 12 features, in display order.";
  sync();
})();
