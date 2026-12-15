// Salg vælger én vare og ét antal. Serveren kontrollerer lageret igen ved klik.
const sale = document.querySelector('form[action="/arbejde/sell"]');
const [sell, request] = sale.querySelectorAll("button");

function showNextStep() {
  const product = sale.elements.product_id.selectedOptions[0];
  const missing = sale.elements.quantity.valueAsNumber - Number(product.dataset.available);
  const shortage = missing > 0;
  // Enter skal vælge den samme handling som den synlige knap.
  if (shortage !== request.matches(":first-of-type")) {
    if (shortage) sell.before(request);
    else request.before(sell);
  }
  sell.disabled = sell.hidden = shortage;
  request.disabled = request.hidden = !shortage;
  sale.querySelector("[data-request-fields]").hidden = !shortage;
  sale.elements.needed_on.disabled = sale.elements.comment.disabled = !shortage;
  sale.elements.needed_on.required = shortage;
  sale.querySelector("output").textContent = shortage
    ? `Der mangler ${missing} ${missing === 1 ? "kasse" : "kasser"}.`
    : "";
}

sale.addEventListener("input", showNextStep);
window.addEventListener("pageshow", showNextStep);
showNextStep();
