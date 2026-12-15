// Datoen i formularen følger lagerets danske kalender, også ved sommertid og årsskifte.
const delivery = document.getElementById("levering");
const { product_id: productChoice, needed_on: neededOn } = delivery.form.elements;
let suggested = "";

function showDelivery() {
  const days = Number(productChoice.selectedOptions[0].dataset.days);
  if (!days) {
    delivery.textContent = "";
    delivery.classList.remove("notice");
    return;
  }
  const arrival = new Date(neededOn.min + "T00:00:00Z");
  arrival.setUTCDate(arrival.getUTCDate() + days);
  const earliest = arrival.toISOString().slice(0, 10);
  // Bevar en dato, som medarbejderen selv har valgt.
  if (!neededOn.value || neededOn.value === suggested) neededOn.value = earliest;
  suggested = earliest;
  showTiming();
}

function showTiming() {
  const days = Number(productChoice.selectedOptions[0].dataset.days);
  if (!days) return;
  const late = (Date.parse(suggested) - neededOn.valueAsNumber) / 86400000;
  const when = suggested.split("-").reverse().join(".");
  delivery.classList.toggle("notice", late > 0);
  delivery.textContent = `Normal leveringstid er ${days} ${days === 1 ? "dag" : "dage"}. Tidligste levering er ${when}.`
    + (late > 0 ? ` Det er ${late} ${late === 1 ? "dag" : "dage"} for sent. Du kan stadig sende ønsket til Indkøb.` : "");
}

productChoice.addEventListener("change", showDelivery);
neededOn.addEventListener("input", showTiming);
window.addEventListener("pageshow", showDelivery);
showDelivery();
