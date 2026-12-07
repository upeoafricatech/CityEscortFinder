const search = document.querySelector('.owner-sheet-search');
if (search) {
  const toggle = search.querySelector('button');
  const field = search.querySelector('input[type="search"]');
  function setSearchOpen(open) {
    field.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    (open ? field : toggle).focus();
  }
  toggle.addEventListener('click', () => {
    if (field.hidden) setSearchOpen(true);
    else search.requestSubmit();
  });
  field.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      setSearchOpen(false);
    }
  });
}

const dialog = document.getElementById('owner-sheet-delete');
if (dialog) {
  const name = document.getElementById('owner-sheet-delete-name');
  const confirm = document.getElementById('owner-sheet-confirm');
  document.querySelectorAll('[data-delete-url]').forEach((button) => {
    button.addEventListener('click', () => {
      name.textContent = button.dataset.recordName;
      confirm.formAction = button.dataset.deleteUrl;
      dialog.showModal();
    });
  });
  document.getElementById('owner-sheet-cancel').addEventListener('click', () => dialog.close());
}
