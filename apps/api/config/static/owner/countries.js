document.querySelectorAll('[data-place-picker]').forEach(form => {
  form.querySelector('[data-picker-submit]').hidden = true;
  form.querySelector('select').addEventListener('change', () => form.requestSubmit());
});

const placesDelete = document.getElementById('country-place-delete');
if (placesDelete) {
  const form = placesDelete.querySelector('form');
  document.querySelectorAll('[data-place-delete-kind]').forEach(button => {
    button.addEventListener('click', () => {
      const { placeDeleteKind, placeName, placeLocation, placeArea } = button.dataset;
      placesDelete.querySelector('[data-place-delete-name]').textContent = placeName;
      form.elements.namedItem('place_kind').value = placeDeleteKind;
      form.elements.namedItem('location').value = placeLocation;
      form.elements.namedItem('area').value = placeArea;
      placesDelete.showModal();
    });
  });
  placesDelete.querySelector('[data-place-delete-cancel]').addEventListener('click', () => placesDelete.close());
}
