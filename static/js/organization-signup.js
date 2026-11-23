/* Progressive disclosure only; every condition is revalidated on the server. */
(() => {
  const mode = document.getElementById('id_organization_mode');
  if (!mode) return;
  const update = () => {
    document.getElementById('organization-create-fields').hidden = mode.value === 'JOIN';
    document.getElementById('organization-join-fields').hidden = mode.value !== 'JOIN';
    const supplier = document.querySelector('.fresh-supplier-fields');
    const selected = document.querySelector('[name=signup_type]:checked');
    if (supplier) {
      supplier.hidden = !selected || selected.value !== 'SUPPLIER';
      supplier.open = !supplier.hidden;
    }
  };
  mode.addEventListener('change', update);
  document.querySelectorAll('[name=signup_type]').forEach(field => field.addEventListener('change', update));
  update();
})();
