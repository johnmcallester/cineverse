document.addEventListener("DOMContentLoaded", () => {
  const inputs = [...document.querySelectorAll('input[name="seats"]:not(:disabled)')];
  const count = document.getElementById("selected-count");
  const total = document.getElementById("selected-total");
  const button = document.getElementById("reserve-button");
  const format = value => new Intl.NumberFormat("en-TZ").format(value);
  function update() {
    const selected = inputs.filter(input => input.checked);
    const amount = selected.reduce((sum, input) => sum + Number(input.dataset.price || 0), 0);
    count.textContent = selected.length + (selected.length === 1 ? " seat" : " seats");
    total.textContent = "TZS " + format(amount);
    button.disabled = selected.length === 0;
  }
  inputs.forEach(input => input.addEventListener("change", update));
  update();
});
