(() => {
  const form = document.getElementById("appearance-form");
  if (!form) return;

  const layout = form.querySelector(".appearance-layout");
  const preview = form.querySelector(".brand-preview");
  const brandName = form.elements.namedItem("brand_name");
  for (const fieldName of ["brand_name", "short_name", "tagline", "description"]) {
    const field = form.elements.namedItem(fieldName);
    if (!field) continue;
    const elements = preview.querySelectorAll(`[data-preview="${fieldName}"]`);
    const render = () => {
      let fallback = field.placeholder || (fieldName === "brand_name" ? preview.dataset.brandName : "");
      if (fieldName === "short_name" && brandName?.value.trim()) {
        fallback = brandName.value.trim().slice(0, 16);
      }
      for (const element of elements) {
        element.textContent = field.value.trim() || fallback;
      }
    };
    field.addEventListener("input", render);
    if (fieldName === "short_name") brandName?.addEventListener("input", render);
    render();
  }

  for (const [fieldName, property] of [["primary_color", "--preview-primary"], ["dark_accent", "--preview-accent"]]) {
    const field = form.elements.namedItem(fieldName);
    if (!field) continue;
    const render = () => {
      const color = field.value.trim() || field.placeholder;
      if (/^#[0-9a-f]{6}$/i.test(color)) {
        layout.style.setProperty(property, color);
      } else {
        layout.style.removeProperty(property);
      }
    };
    field.addEventListener("input", render);
    render();
  }

  for (const mark of preview.querySelectorAll("[data-asset]")) {
    const field = form.elements.namedItem(mark.dataset.asset);
    if (!field) continue;
    const remove = form.elements.namedItem(`remove_${mark.dataset.asset}`);
    const image = mark.querySelector("img");
    const fallback = mark.querySelector("span");
    const saved = image.getAttribute("src");
    let fileUrl;

    const show = (src) => {
      if (src) image.setAttribute("src", src);
      else image.removeAttribute("src");
      image.hidden = !src;
      fallback.hidden = Boolean(src);
    };
    const render = () => {
      if (fileUrl) URL.revokeObjectURL(fileUrl);
      fileUrl = undefined;
      const file = field.files[0];
      if (!remove?.checked && file && file.size <= 2_000_000 && ["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
        fileUrl = URL.createObjectURL(file);
      }
      show(remove?.checked ? image.dataset.default : fileUrl || saved);
    };
    image.addEventListener("error", () => {
      image.hidden = true;
      fallback.hidden = false;
    });
    field.addEventListener("change", render);
    remove?.addEventListener("change", render);
    if (field.files.length || remove?.checked) render();
  }
})();
