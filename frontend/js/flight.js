/**
 * Flight search, sorting, filtering, and booking workflow.
 */
document.addEventListener("DOMContentLoaded", async () => {
  await VHAuth.hydrateSession("flight");

  const depInput = document.getElementById("flDepCity");
  const arrInput = document.getElementById("flArrCity");
  const depDateInput = document.getElementById("flDepDate");
  const retDateInput = document.getElementById("flRetDate");
  const paxInput = document.getElementById("flPax");
  const classInput = document.getElementById("flClass");

  depInput.value = VHApi.getParam("departure_city") || "";
  arrInput.value = VHApi.getParam("arrival_city") || "";
  depDateInput.value = VHApi.getParam("departure_date") || VHApi.todayISO(0);
  retDateInput.value = VHApi.getParam("return_date") || "";
  paxInput.value = VHApi.getParam("passengers") || "1";
  if (VHApi.getParam("travel_class")) classInput.value = VHApi.getParam("travel_class");

  try {
    const meta = await VHApi.request("/api/flights/meta");
    document.getElementById("flightCityList").innerHTML = (meta.cities || [])
      .map((c) => `<option value="${VHApi.escapeHtml(c)}"></option>`)
      .join("");
    const airSel = document.getElementById("flAirline");
    (meta.airlines || []).forEach((a) => {
      const opt = document.createElement("option");
      opt.value = a;
      opt.textContent = a;
      airSel.appendChild(opt);
    });
  } catch (_e) {}

  let activeFlight = null;
  const modal = new bootstrap.Modal(document.getElementById("flightBookModal"));

  async function searchFlights() {
    const selectedClass = classInput.value || "Economy";
    const paxCount = Math.max(1, Number(paxInput.value || 1));
    const isRoundTrip = Boolean(retDateInput.value);

    const params = new URLSearchParams({
      departure_city: depInput.value.trim(),
      arrival_city: arrInput.value.trim(),
      departure_date: depDateInput.value.trim(),
      travel_class: selectedClass,
      passengers: paxCount,
      airline: document.getElementById("flAirline").value,
      stops: document.getElementById("flStops").value,
      sort: document.getElementById("flSort").value,
    });

    const container = document.getElementById("flResultsContainer");
    container.innerHTML = `<div class="vh-card p-4 text-center text-muted">Searching demonstration flight inventory...</div>`;
    try {
      const data = await VHApi.request(`/api/flights/search?${params.toString()}`);
      document.getElementById("flResultsCount").textContent = `${data.count} demonstration flight(s) available in ${selectedClass}`;
      if (!data.flights || data.flights.length === 0) {
        container.innerHTML = `<div class="vh-card p-4 text-center text-muted">No matching flights found for ${VHApi.escapeHtml(selectedClass)}. Try clearing city filters or switching cabin class.</div>`;
        return;
      }

      container.innerHTML = data.flights
        .map((fl) => {
          const cls = (fl.classes || {})[selectedClass] || { fare: 0, available_seats: 0 };
          const totalEst = Number(cls.fare || 0) * paxCount * (isRoundTrip ? 2 : 1);
          return `
          <div class="vh-card vh-card-hover p-3 p-md-4">
            <div class="row align-items-center g-3">
              <div class="col-md-3">
                <h5 class="fw-bold mb-1">${VHApi.escapeHtml(fl.airline)}</h5>
                <span class="badge bg-primary-subtle text-primary">${VHApi.escapeHtml(fl.flight_number)}</span>
                <div class="small text-muted mt-2"><i class="bi bi-luggage me-1"></i>${VHApi.escapeHtml(fl.baggage)}</div>
              </div>
              <div class="col-md-5">
                <div class="d-flex justify-content-between align-items-center">
                  <div>
                    <div class="fs-5 fw-bold">${VHApi.escapeHtml(fl.departure_time)}</div>
                    <div class="small text-muted">${VHApi.escapeHtml(fl.departure_city)}</div>
                  </div>
                  <div class="text-center px-2">
                    <div class="small text-muted">${VHApi.escapeHtml(fl.duration)}</div>
                    <div class="border-top border-primary my-1"></div>
                    <div class="small text-success">${VHApi.escapeHtml(fl.stops || "Non-stop")}</div>
                  </div>
                  <div class="text-end">
                    <div class="fs-5 fw-bold">${VHApi.escapeHtml(fl.arrival_time)}</div>
                    <div class="small text-muted">${VHApi.escapeHtml(fl.arrival_city)}</div>
                  </div>
                </div>
                <div class="small text-muted mt-2">${cls.available_seats} demo seat(s) left in ${VHApi.escapeHtml(selectedClass)}</div>
              </div>
              <div class="col-md-4 text-md-end">
                <div class="fs-4 fw-bold text-primary">${VHApi.formatINR(totalEst)}</div>
                <div class="small text-muted mb-2">${isRoundTrip ? "Round Trip" : "One Way"} (${paxCount} pax)</div>
                <button class="btn vh-btn-primary w-100 select-flight-btn" data-flight-id="${fl._id}">Book Flight</button>
              </div>
            </div>
          </div>`;
        })
        .join("");

      document.querySelectorAll(".select-flight-btn").forEach((btn) => {
        btn.addEventListener("click", () => openFlightModal(btn.dataset.flightId));
      });
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger">${VHApi.escapeHtml(err.message)}</div>`;
    }
  }

  async function openFlightModal(flightId) {
    document.getElementById("flModalError").classList.add("d-none");
    const data = await VHApi.request(`/api/flights/${flightId}`);
    activeFlight = data.flight;
    const selectedClass = classInput.value || "Economy";
    const paxCount = Math.max(1, Number(paxInput.value || 1));
    const isRoundTrip = Boolean(retDateInput.value);
    const fare = Number(((activeFlight.classes || {})[selectedClass] || {}).fare || 0);
    const total = fare * paxCount * (isRoundTrip ? 2 : 1);

    document.getElementById("flSummaryBox").innerHTML = `
      <strong>${VHApi.escapeHtml(activeFlight.airline)} (${VHApi.escapeHtml(activeFlight.flight_number)})</strong> · ${VHApi.escapeHtml(selectedClass)}<br/>
      ${VHApi.escapeHtml(activeFlight.departure_city)} (${activeFlight.departure_time}) &rarr; ${VHApi.escapeHtml(activeFlight.arrival_city)} (${activeFlight.arrival_time})<br/>
      Departure: ${VHApi.escapeHtml(depDateInput.value || VHApi.todayISO(0))} ${isRoundTrip ? `| Return: ${VHApi.escapeHtml(retDateInput.value)}` : "(One Way)"}<br/>
      Baggage: ${VHApi.escapeHtml(activeFlight.baggage)}
    `;
    document.getElementById("flModalTotal").textContent = `Total Fare: ${VHApi.formatINR(total)}`;

    const user = VHAuth.getUser();
    document.getElementById("flPassengerInputs").innerHTML = Array.from({ length: paxCount })
      .map(
        (_, i) => `
      <div class="row g-2 p-2 bg-light rounded">
        <div class="col-6">
          <input type="text" class="form-control form-control-sm fl-pax-name" placeholder="Traveler ${i + 1} Full Name" value="${
            i === 0 && user ? VHApi.escapeHtml(user.full_name || "") : ""
          }" required />
        </div>
        <div class="col-3">
          <input type="number" class="form-control form-control-sm fl-pax-age" placeholder="Age" value="30" min="1" max="110" required />
        </div>
        <div class="col-3">
          <select class="form-select form-select-sm fl-pax-gender">
            <option value="Male">Male</option>
            <option value="Female">Female</option>
            <option value="Other">Other</option>
          </select>
        </div>
      </div>`
      )
      .join("");

    modal.show();
  }

  document.getElementById("confirmFlightBookingBtn").addEventListener("click", async () => {
    const errBox = document.getElementById("flModalError");
    errBox.classList.add("d-none");
    const user = VHAuth.getUser();
    if (!user || user.role !== "passenger") {
      window.location.href = `/login.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
      return;
    }

    const names = [...document.querySelectorAll(".fl-pax-name")];
    const ages = [...document.querySelectorAll(".fl-pax-age")];
    const genders = [...document.querySelectorAll(".fl-pax-gender")];
    const passengers = names.map((el, i) => ({
      name: el.value.trim(),
      age: Number(ages[i].value || 28),
      gender: genders[i].value,
    }));

    if (passengers.some((p) => p.name.length < 2)) {
      errBox.textContent = "Please enter full name for every traveler.";
      errBox.classList.remove("d-none");
      return;
    }

    try {
      const res = await VHApi.request("/api/bookings", {
        method: "POST",
        body: {
          service_type: "flight",
          service_id: activeFlight._id,
          travel_class: classInput.value || "Economy",
          departure_date: depDateInput.value || VHApi.todayISO(0),
          return_date: retDateInput.value || "",
          passengers,
        },
      });
      modal.hide();
      window.location.href = `/payment.html?booking_id=${encodeURIComponent(res.booking.booking_id)}`;
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("d-none");
    }
  });

  document.getElementById("flightSearchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    searchFlights();
  });
  ["flSort", "flAirline", "flStops"].forEach((id) => {
    document.getElementById(id).addEventListener("change", searchFlights);
  });

  searchFlights();
});
