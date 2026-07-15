// small helper for forms (no frameworks)
function postForm(path, params) {
  const form = document.createElement('form');
  form.method = 'POST';
  form.action = path;
  for (const key in params) {
    const input = document.createElement('input');
    input.type = 'hidden';
    input.name = key;
    input.value = params[key];
    form.appendChild(input);
  }
  document.body.appendChild(form);
  form.submit();
}
