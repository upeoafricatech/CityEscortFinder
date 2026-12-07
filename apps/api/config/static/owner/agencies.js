const agencyToggles = document.querySelectorAll('.agency-toggle');
for (const toggle of agencyToggles) {
  const row = document.getElementById(toggle.getAttribute('aria-controls'));
  function expand(open) {
    row.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
  }
  toggle.addEventListener('click', () => expand(row.hidden));
  if ('#' + toggle.closest('tr').id === window.location.hash) expand(true);
}
