const searchForm = document.querySelector("#search-form");
const originSelect = document.querySelector("#origin");
const destinationSelect = document.querySelector("#destination");
const dateInput = document.querySelector("#travel-date");
const passengerSelect = document.querySelector("#passengers");
const notice = document.querySelector("#notice");
const resultsSection = document.querySelector("#results-section");
const flightList = document.querySelector("#flight-list");
const bookingDialog = document.querySelector("#booking-dialog");
const confirmationDialog = document.querySelector("#confirmation-dialog");

let selectedFlight = null;
let currentBooking = null;

function localDateString(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function showNotice(message, type = "error") {
  notice.textContent = message;
  notice.classList.toggle("success", type === "success");
  notice.hidden = false;
}

function clearNotice() {
  notice.hidden = true;
  notice.textContent = "";
}

async function requestJson(url, options) {
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "Something went wrong. Please try again.");
  }
  return payload;
}

function addAirportOptions(select, airports) {
  select.replaceChildren();
  for (const airport of airports) {
    const option = document.createElement("option");
    option.value = airport.code;
    option.textContent = `${airport.city} (${airport.code})`;
    select.append(option);
  }
}

async function loadAirports() {
  try {
    const airports = await requestJson("/api/airports");
    addAirportOptions(originSelect, airports);
    addAirportOptions(destinationSelect, airports);
    originSelect.value = "JFK";
    destinationSelect.value = "LAX";
  } catch (error) {
    showNotice(error.message);
    originSelect.innerHTML = '<option value="">Airports unavailable</option>';
    destinationSelect.innerHTML = '<option value="">Airports unavailable</option>';
  }
}

function formatTime(value) {
  return new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" })
    .format(new Date(value));
}

function formatMoney(value) {
  return new Intl.NumberFormat(undefined, {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}

function createFlightCard(flight) {
  const card = document.createElement("article");
  card.className = `flight-card${flight.is_recommended ? " recommended" : ""}`;
  if (flight.is_recommended) {
    const tag = document.createElement("span");
    tag.className = "recommendation-tag";
    tag.textContent = flight.recommendation_label;
    card.append(tag);
  }

  const airlineBlock = document.createElement("div");
  airlineBlock.className = "airline-block";
  const airline = document.createElement("div");
  airline.className = "airline-name";
  const icon = document.createElement("span");
  icon.className = "airline-icon";
  icon.textContent = flight.flight_number.slice(0, 2);
  const airlineName = document.createElement("span");
  airlineName.textContent = `${flight.flight_number} · Sample airline`;
  airline.append(icon, airlineName);

  const times = document.createElement("div");
  times.className = "flight-times";
  const departure = document.createElement("strong");
  departure.textContent = formatTime(flight.departure_at);
  const route = document.createElement("span");
  route.className = "flight-route";
  const duration = document.createElement("span");
  duration.textContent = `${Math.floor(flight.duration_min / 60)}h ${flight.duration_min % 60}m`;
  route.append(duration);
  const arrival = document.createElement("strong");
  arrival.textContent = formatTime(flight.arrival_at);
  times.append(departure, route, arrival);
  const locations = document.createElement("div");
  locations.className = "flight-location";
  locations.textContent = `${flight.origin}  →  ${flight.destination}`;
  airlineBlock.append(airline, times, locations);

  const meta = document.createElement("div");
  meta.className = "flight-meta";
  const seats = document.createElement("span");
  seats.textContent = `${flight.seats_left} seats available`;
  const carbon = document.createElement("span");
  carbon.textContent = `~${flight.carbon_kg} kg CO₂ / traveller`;
  const model = document.createElement("span");
  model.textContent = "ML estimated fare";
  meta.append(seats, carbon, model);

  const fare = document.createElement("div");
  fare.className = "fare-block";
  const amount = document.createElement("strong");
  amount.textContent = formatMoney(flight.predicted_fare);
  const perTraveller = document.createElement("span");
  perTraveller.textContent = "estimated / traveller";
  fare.append(amount, perTraveller);

  const book = document.createElement("button");
  book.className = "primary-button book-button";
  book.type = "button";
  book.textContent = "Select";
  book.addEventListener("click", () => openBooking(flight));
  card.append(airlineBlock, meta, fare, book);
  return card;
}

async function searchFlights(event) {
  event.preventDefault();
  clearNotice();
  resultsSection.hidden = false;
  flightList.replaceChildren();
  const loading = document.createElement("div");
  loading.className = "empty-state";
  loading.textContent = "Finding flights...";
  flightList.append(loading);

  const params = new URLSearchParams({
    origin: originSelect.value,
    destination: destinationSelect.value,
    date: dateInput.value,
    passengers: passengerSelect.value,
  });

  try {
    const payload = await requestJson(`/api/search?${params}`);
    document.querySelector("#results-count").textContent =
      `${payload.count} ${payload.count === 1 ? "flight" : "flights"} found`;
    flightList.replaceChildren();
    if (payload.flights.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "No flights found for this route and date. Try another date or route.";
      flightList.append(empty);
      return;
    }
    for (const flight of payload.flights) {
      flightList.append(createFlightCard(flight));
    }
  } catch (error) {
    flightList.replaceChildren();
    showNotice(error.message);
  }
}

function openBooking(flight) {
  selectedFlight = flight;
  document.querySelector("#selected-flight-summary").textContent =
    `${flight.flight_number} · ${flight.origin_city} to ${flight.destination_city} · `
    + `${formatTime(flight.departure_at)} · ${formatMoney(flight.estimated_total)} total`;
  document.querySelector("#booking-error").hidden = true;
  document.querySelector("#booking-form").reset();
  bookingDialog.showModal();
}

async function submitBooking(event) {
  event.preventDefault();
  if (!selectedFlight) return;
  const errorBox = document.querySelector("#booking-error");
  const submitButton = event.currentTarget.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  submitButton.textContent = "Saving...";
  try {
    const booking = await requestJson("/api/bookings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        flight_id: selectedFlight.id,
        passenger_name: document.querySelector("#passenger-name").value,
        email: document.querySelector("#passenger-email").value,
        passengers: Number(passengerSelect.value),
      }),
    });
    bookingDialog.close();
    document.querySelector("#confirmation-pnr").textContent = booking.pnr;
    document.querySelector("#confirmation-message").textContent =
      `Reservation saved for ${booking.passenger_name}. Total: ${formatMoney(booking.total_amount)}.`;
    confirmationDialog.showModal();
    selectedFlight = null;
    await searchFlights(new Event("submit", { cancelable: true }));
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Reserve flight";
  }
}

function showManagePanel() {
  const panel = document.querySelector("#manage-panel");
  panel.hidden = false;
  panel.scrollIntoView({ behavior: "smooth", block: "center" });
  document.querySelector("#manage-pnr").focus({ preventScroll: true });
}

async function lookupBooking(event) {
  event.preventDefault();
  clearNotice();
  const details = document.querySelector("#booking-details");
  details.replaceChildren();
  const params = new URLSearchParams({
    pnr: document.querySelector("#manage-pnr").value.trim(),
    email: document.querySelector("#manage-email").value.trim(),
  });
  try {
    const booking = await requestJson(`/api/bookings?${params}`);
    currentBooking = booking;
    renderBooking(booking);
  } catch (error) {
    currentBooking = null;
    showNotice(error.message);
  }
}

function renderBooking(booking) {
  const details = document.querySelector("#booking-details");
  details.replaceChildren();
  const summary = document.createElement("div");
  summary.className = "booking-summary";
  const text = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = `${booking.flight_number} · ${booking.origin} to ${booking.destination}`;
  const description = document.createElement("p");
  description.textContent =
    `${booking.passenger_name} · ${booking.passengers} traveller(s) · `
    + `${formatTime(booking.departure_at)} · ${formatMoney(booking.total_amount)}`;
  text.append(title, description);
  const status = document.createElement("span");
  status.className = `status-pill${booking.status === "CANCELLED" ? " cancelled" : ""}`;
  status.textContent = booking.status;
  summary.append(text, status);
  details.append(summary);
  if (booking.status === "CONFIRMED") {
    const cancel = document.createElement("button");
    cancel.className = "cancel-button";
    cancel.type = "button";
    cancel.textContent = "Cancel reservation";
    cancel.addEventListener("click", cancelBooking);
    details.append(cancel);
  }
}

async function cancelBooking() {
  if (!currentBooking) return;
  const confirmed = window.confirm("Cancel this demo reservation?");
  if (!confirmed) return;
  try {
    await requestJson(`/api/bookings/${encodeURIComponent(currentBooking.pnr)}/cancel`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: currentBooking.email }),
    });
    currentBooking = { ...currentBooking, status: "CANCELLED" };
    renderBooking(currentBooking);
    await searchFlights(new Event("submit", { cancelable: true }));
    showNotice("Reservation cancelled and seats returned to availability.", "success");
  } catch (error) {
    showNotice(error.message);
  }
}

searchForm.addEventListener("submit", searchFlights);
document.querySelector("#booking-form").addEventListener("submit", submitBooking);
document.querySelector("#manage-form").addEventListener("submit", lookupBooking);
document.querySelector("#open-manage").addEventListener("click", showManagePanel);
document.querySelector("#close-manage").addEventListener("click", () => {
  document.querySelector("#manage-panel").hidden = true;
});
document.querySelector("#close-booking").addEventListener("click", () => bookingDialog.close());
document.querySelector("#close-confirmation").addEventListener("click", () => confirmationDialog.close());
document.querySelector("#done-confirmation").addEventListener("click", () => confirmationDialog.close());
document.querySelector("#swap-airports").addEventListener("click", () => {
  const origin = originSelect.value;
  originSelect.value = destinationSelect.value;
  destinationSelect.value = origin;
});

dateInput.min = localDateString(new Date());
dateInput.value = localDateString(new Date(Date.now() + 86400000));
loadAirports();
