// GitHub Pages demo. All reservations stay in this browser.
const demoStorageKey = "aerova-pages-bookings-v1";
let demoModelPromise;

function demoModel() {
  if (!demoModelPromise) {
    demoModelPromise = fetch("./model.json").then(response => {
      if (!response.ok) throw new Error("Could not load the fare model.");
      return response.json();
    });
  }
  return demoModelPromise;
}

function demoBookings() {
  try {
    const saved = JSON.parse(localStorage.getItem(demoStorageKey) || "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

function demoSave(bookings) {
  localStorage.setItem(demoStorageKey, JSON.stringify(bookings));
}

function demoDate(date) {
  return [date.getFullYear(), String(date.getMonth() + 1).padStart(2, "0"),
    String(date.getDate()).padStart(2, "0")].join("-");
}

function demoTimestamp(date) {
  return demoDate(date) + "T" + String(date.getHours()).padStart(2, "0")
    + ":" + String(date.getMinutes()).padStart(2, "0");
}

function demoFare(trees, features) {
  let sum = 0;
  for (const tree of trees) {
    let index = 0;
    while (tree[index][0] !== -1) {
      const [left, right, feature, threshold] = tree[index];
      index = Math.fround(features[feature]) <= threshold ? left : right;
    }
    sum += tree[index][4];
  }
  return Math.max(45, sum / trees.length);
}

function demoRound(value) {
  return Math.round(value * 100) / 100;
}

function demoFlights(model, params, bookings) {
  const origin = params.get("origin");
  const destination = params.get("destination");
  const date = params.get("date");
  const passengers = Number(params.get("passengers"));
  const airports = new Map(model.airports.map(([code, city, name]) => [code, { code, city, name }]));
  if (!airports.has(origin) || !airports.has(destination) || origin === destination)
    throw new Error("Choose two different airports.");
  if (!Number.isInteger(passengers) || passengers < 1 || passengers > 9)
    throw new Error("Choose between 1 and 9 travellers.");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date || "")) throw new Error("Choose a valid date.");
  const day = new Date(date + "T00:00");
  const now = new Date();
  const today = new Date(demoDate(now) + "T00:00");
  const days = Math.round((Date.UTC(day.getFullYear(), day.getMonth(), day.getDate())
    - Date.UTC(today.getFullYear(), today.getMonth(), today.getDate())) / 86400000);
  if (!Number.isFinite(days) || days < 0) throw new Error("Travel date cannot be in the past.");
  if (days > 20) return [];
  const flights = [];
  model.routes.forEach(([from, to, distance, carrier], routeIndex) => {
    if (from !== origin || to !== destination) return;
    [9, 17].forEach((hour, slot) => {
      const departure = new Date(day);
      departure.setHours(hour, 0, 0, 0);
      if (departure < now) return;
      const id = [date, routeIndex, slot].join("-");
      const used = bookings.filter(b => b.flight_id === id && b.status === "CONFIRMED")
        .reduce((total, b) => total + b.passengers, 0);
      const seats = 120 - used;
      if (seats < passengers) return;
      const duration = Math.max(65, Math.floor(distance / 13.5));
      const arrival = new Date(departure.getTime() + duration * 60000);
      const fare = demoFare(model.trees, [distance, days, used / 120, hour,
        Number(day.getDay() === 0 || day.getDay() === 6)]);
      flights.push({
        id, flight_number: carrier + (101 + routeIndex * 10 + slot),
        origin, destination, origin_city: airports.get(origin).city,
        destination_city: airports.get(destination).city,
        departure_at: demoTimestamp(departure), arrival_at: demoTimestamp(arrival),
        duration_min: duration, seats_left: seats, predicted_fare: demoRound(fare),
        estimated_total: demoRound(fare * passengers), carbon_kg: Math.round(distance * 0.9) / 10,
        is_recommended: false, recommendation_label: ""
      });
    });
  });
  if (flights.length) {
    const maxFare = Math.max(...flights.map(f => f.predicted_fare));
    const maxDuration = Math.max(...flights.map(f => f.duration_min));
    const maxCarbon = Math.max(...flights.map(f => f.carbon_kg));
    const score = f => .55 * f.predicted_fare / maxFare
      + .30 * f.duration_min / maxDuration + .15 * f.carbon_kg / maxCarbon;
    const best = flights.reduce((a, b) => score(a) <= score(b) ? a : b);
    best.is_recommended = true;
    best.recommendation_label = "Best overall";
  }
  return flights;
}

async function demoRequest(url, options = {}) {
  const parsed = new URL(url, "https://demo.invalid");
  const model = await demoModel();
  const bookings = demoBookings();
  if (parsed.pathname === "/api/airports") {
    return model.airports.map(([code, city, name]) => ({ code, city, name }));
  }
  if (parsed.pathname === "/api/search") {
    const flights = demoFlights(model, parsed.searchParams, bookings);
    return { flights, count: flights.length };
  }
  const body = options.body ? JSON.parse(options.body) : {};
  if (parsed.pathname === "/api/bookings" && options.method === "POST") {
    const name = String(body.passenger_name || "").trim();
    const email = String(body.email || "").trim().toLowerCase();
    const passengers = Number(body.passengers);
    if (!name || name.length > 100) throw new Error("Enter a passenger name.");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new Error("Enter a valid email address.");
    const [routeIndex, slot] = String(body.flight_id).slice(11).split("-");
    const route = model.routes[Number(routeIndex)];
    if (!route || !["0", "1"].includes(slot)) throw new Error("Choose a valid flight.");
    const params = new URLSearchParams({ origin: route[0], destination: route[1],
      date: String(body.flight_id).slice(0, 10), passengers: String(passengers) });
    const flight = demoFlights(model, params, bookings).find(f => f.id === body.flight_id);
    if (!flight) throw new Error("This flight is unavailable.");
    let pnr;
    do {
      const bytes = crypto.getRandomValues(new Uint8Array(3));
      pnr = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("").toUpperCase();
    } while (bookings.some(b => b.pnr === pnr));
    const booking = { ...flight, pnr, flight_id: flight.id, passenger_name: name,
      email, passengers, total_amount: flight.estimated_total, status: "CONFIRMED" };
    bookings.push(booking);
    demoSave(bookings);
    return booking;
  }
  if (parsed.pathname === "/api/bookings") {
    const pnr = (parsed.searchParams.get("pnr") || "").trim().toUpperCase();
    const email = (parsed.searchParams.get("email") || "").trim().toLowerCase();
    const booking = bookings.find(b => b.pnr === pnr && b.email === email);
    if (!booking) throw new Error("No booking matches that reference and email in this browser.");
    return booking;
  }
  const cancel = parsed.pathname.match(/^\/api\/bookings\/([A-Z0-9]+)\/cancel$/i);
  if (cancel && options.method === "POST") {
    const booking = bookings.find(b => b.pnr === cancel[1].toUpperCase()
      && b.email === String(body.email || "").trim().toLowerCase());
    if (!booking) throw new Error("Booking not found.");
    if (booking.status !== "CONFIRMED") throw new Error("This booking is already cancelled.");
    booking.status = "CANCELLED";
    demoSave(bookings);
    return { pnr: booking.pnr, status: booking.status };
  }
  throw new Error("Unknown demo action.");
}
