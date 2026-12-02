/**
 * Bus search, filtering, interactive seat selection, and booking creation.
 */
document.addEventListener("DOMContentLoaded", async () => {
  await VHAuth.hydrateSession("bus");

  const fromInput = document.getElementById("busFrom");
  const toInput = document.getElementById("busTo");
  const dateInput = document.getElementById("busDate");
  const paxInput = document.getElementById("busPassengers");

  fromInput.value = VHApi.getParam("from") || "Hyderabad";
  toInput.value = VHApi.getParam("to") || "Bengaluru";
  dateInput.value = VHApi.getParam("date") || VHApi.todayISO(0);
  paxInput.value = VHApi.getParam("passengers") || "1";

  try {
    const meta = await VHApi.request("/api/buses/meta");
    document.getElementById("busCityList").innerHTML = (meta.cities || [])
      .map((c) => `<option value="${VHApi.escapeHtml(c)}"></option>`)
      .join("");
  } catch (_e) {}

  let activeBus = null;
  let selectedSeats = [];
  const seatModal = new bootstrap.Modal(document.getElementById("busSeatModal"));

  async function fetchAndRenderBuses() {
    const params = new URLSearchParams({
      from: fromInput.value.trim(),
      to: toInput.value.trim(),
      date: dateInput.value.trim(),
      passengers: paxInput.value || "1",
      sort: document.getElementById("filterBusSort").value,
      ac: document.getElementById("filterBusAc").value,
      seat_style: document.getElementById("filterBusStyle").value,
      departure_slot: document.getElementById("filterBusSlot").value,
      min_rating: document.getElementById("filterBusRating").value,
    });
    const container = document.getElementById("busResultsContainer");
    container.innerHTML = `<div class="vh-card p-4 text-center text-muted">Searching demonstration bus inventory...</div>`;
    try {
      const data = await VHApi.request(`/api/buses/search?${params.toString()}`);
      document.getElementById("busResultsCount").textContent = `${data.count} demonstration bus option(s) found`;
      if (!data.buses || data.buses.length === 0) {
        container.innerHTML = `
          <div class="vh-card p-4 text-center">
            <i class="bi bi-bus-front fs-1 text-muted d-block mb-2"></i>
            <h6 class="fw-bold">No buses matched your filters</h6>
            <p class="small text-muted mb-0">Try clearing the date or filters, or search routes like Hyderabad → Bengaluru, Mumbai → Pune, Chennai → Bengaluru, or Delhi → Jaipur.</p>
          </div>`;
        return;
      }

      container.innerHTML = data.buses
        .map(
          (b) => `
        <div class="vh-card vh-card-hover p-3 p-md-4">
          <div class="row align-items-center g-3">
            <div class="col-md-4">
              <div class="d-flex align-items-center gap-2 mb-1">
                <h5 class="fw-bold mb-0">${VHApi.escapeHtml(b.operator_name)}</h5>
              </div>
              <div class="small text-muted mb-2">${VHApi.escapeHtml(b.bus_type)}</div>
              <span class="badge bg-success-subtle text-success me-1"><i class="bi bi-star-fill me-1"></i>${b.rating}</span>
              <span class="badge bg-light text-dark border">${b.available_seats} seats left</span>
            </div>
            <div class="col-md-5">
              <div class="d-flex align-items-center justify-content-between">
                <div>
                  <div class="fs-5 fw-bold">${VHApi.escapeHtml(b.departure_time)}</div>
                  <div class="small text-muted">${VHApi.escapeHtml(b.from_city)}</div>
                </div>
                <div class="text-center px-2">
                  <div class="small text-muted">${VHApi.escapeHtml(b.duration)}</div>
                  <div class="border-top border-primary my-1"></div>
                  <div class="small text-primary">${VHApi.escapeHtml(b.journey_date)}</div>
                </div>
                <div class="text-end">
                  <div class="fs-5 fw-bold">${VHApi.escapeHtml(b.arrival_time)}</div>
                  <div class="small text-muted">${VHApi.escapeHtml(b.to_city)}</div>
                </div>
              </div>
              <div class="small text-muted mt-2">
                <strong>Boarding:</strong> ${(b.boarding_points || []).join(", ")}<br/>
                <strong>Dropping:</strong> ${(b.dropping_points || []).join(", ")}
              </div>
            </div>
            <div class="col-md-3 text-md-end">
              <div class="fs-4 fw-bold text-primary mb-2">${VHApi.formatINR(b.price)}</div>
              <button class="btn vh-btn-primary w-100 select-bus-btn" data-bus-id="${b._id}">
                Select Seats
              </button>
            </div>
          </div>
        </div>`
        )
        .join("");

      document.querySelectorAll(".select-bus-btn").forEach((btn) => {
        btn.addEventListener("click", () => openSeatModal(btn.dataset.busId));
      });
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger">${VHApi.escapeHtml(err.message)}</div>`;
    }
  }

  async function openSeatModal(busId) {
    const errBox = document.getElementById("seatModalError");
    errBox.classList.add("d-none");
    selectedSeats = [];
    try {
      const data = await VHApi.request(`/api/buses/${busId}`);
      activeBus = data.bus;
      document.getElementById("seatModalTitle").textContent = activeBus.operator_name;
      document.getElementById("seatModalSubtitle").textContent = `${activeBus.from_city} → ${activeBus.to_city} | ${activeBus.journey_date} | ${activeBus.bus_type}`;

      document.getElementById("busBoardingSelect").innerHTML = (activeBus.boarding_points || ["Main Terminal"])
        .map((p) => `<option value="${VHApi.escapeHtml(p)}">${VHApi.escapeHtml(p)}</option>`)
        .join("");
      document.getElementById("busDroppingSelect").innerHTML = (activeBus.dropping_points || ["Central Point"])
        .map((p) => `<option value="${VHApi.escapeHtml(p)}">${VHApi.escapeHtml(p)}</option>`)
        .join("");

      const bookedSet = new Set(activeBus.booked_seats || []);
      const grid = document.getElementById("busSeatGrid");
      grid.innerHTML = (activeBus.seat_layout || [])
        .map((seat) => {
          const isBooked = bookedSet.has(seat);
          return `<button type="button" class="seat-btn ${isBooked ? "booked" : ""}" data-seat="${VHApi.escapeHtml(seat)}" ${
            isBooked ? "disabled" : ""
          }>${VHApi.escapeHtml(seat)}</button>`;
        })
        .join("");

      grid.querySelectorAll(".seat-btn:not(:disabled)").forEach((btn) => {
        btn.addEventListener("click", () => toggleSeat(btn));
      });

      refreshSeatSelectionUI();
      seatModal.show();
    } catch (err) {
      VHApi.showToast(err.message, "danger");
    }
  }

  function toggleSeat(btn) {
    const seat = btn.dataset.seat;
    if (selectedSeats.includes(seat)) {
      selectedSeats = selectedSeats.filter((s) => s !== seat);
      btn.classList.remove("selected");
    } else {
      if (selectedSeats.length >= 6) {
        VHApi.showToast("Maximum 6 seats per booking.", "warning");
        return;
      }
      selectedSeats.push(seat);
      btn.classList.add("selected");
    }
    refreshSeatSelectionUI();
  }

  function refreshSeatSelectionUI() {
    const seatsText = document.getElementById("selectedSeatsText");
    const totalText = document.getElementById("selectedSeatsTotal");
    const paxBox = document.getElementById("busPassengerInputs");
    const confirmBtn = document.getElementById("confirmBusBookingBtn");

    if (selectedSeats.length === 0) {
      seatsText.textContent = "None";
      totalText.textContent = "₹0";
      paxBox.innerHTML = `<div class="text-muted small">Click available seats on the layout to add passengers.</div>`;
      confirmBtn.disabled = true;
      return;
    }

    seatsText.textContent = selectedSeats.join(", ");
    totalText.textContent = VHApi.formatINR(selectedSeats.length * Number(activeBus.price || 0));
    confirmBtn.disabled = false;

    const currentUser = VHAuth.getUser();
    paxBox.innerHTML = selectedSeats
      .map(
        (seat, idx) => `
      <div class="p-2 border rounded bg-light-subtle">
        <div class="small fw-bold text-primary mb-1">Seat ${VHApi.escapeHtml(seat)} - Passenger ${idx + 1}</div>
        <div class="row g-2">
          <div class="col-6">
            <input type="text" class="form-control form-control-sm pax-name" placeholder="Full Name" value="${
              idx === 0 && currentUser ? VHApi.escapeHtml(currentUser.full_name || "") : ""
            }" required />
          </div>
          <div class="col-3">
            <input type="number" class="form-control form-control-sm pax-age" placeholder="Age" min="1" max="110" value="26" required />
          </div>
          <div class="col-3">
            <select class="form-select form-select-sm pax-gender">
              <option value="Male">Male</option>
              <option value="Female">Female</option>
              <option value="Other">Other</option>
            </select>
          </div>
        </div>
      </div>`
      )
      .join("");
  }

  document.getElementById("confirmBusBookingBtn").addEventListener("click", async () => {
    const errBox = document.getElementById("seatModalError");
    errBox.classList.add("d-none");

    const user = VHAuth.getUser();
    if (!user || user.role !== "passenger") {
      window.location.href = `/login.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
      return;
    }

    const names = [...document.querySelectorAll(".pax-name")];
    const ages = [...document.querySelectorAll(".pax-age")];
    const genders = [...document.querySelectorAll(".pax-gender")];
    const passengers = names.map((el, i) => ({
      name: el.value.trim(),
      age: Number(ages[i].value || 25),
      gender: genders[i].value,
    }));

    if (passengers.some((p) => p.name.length < 2)) {
      errBox.textContent = "Please enter full name for every selected seat.";
      errBox.classList.remove("d-none");
      return;
    }

    try {
      const res = await VHApi.request("/api/bookings", {
        method: "POST",
        body: {
          service_type: "bus",
          service_id: activeBus._id,
          selected_seats: selectedSeats,
          journey_date: activeBus.journey_date,
          boarding_point: document.getElementById("busBoardingSelect").value,
          dropping_point: document.getElementById("busDroppingSelect").value,
          passengers,
        },
      });
      seatModal.hide();
      window.location.href = `/payment.html?booking_id=${encodeURIComponent(res.booking.booking_id)}`;
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("d-none");
    }
  });

  document.getElementById("busSearchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    fetchAndRenderBuses();
  });

  ["filterBusSort", "filterBusAc", "filterBusStyle", "filterBusSlot", "filterBusRating"].forEach((id) => {
    document.getElementById(id).addEventListener("change", fetchAndRenderBuses);
  });

  document.getElementById("resetBusFilters").addEventListener("click", () => {
    document.getElementById("filterBusSort").value = "price_asc";
    document.getElementById("filterBusAc").value = "";
    document.getElementById("filterBusStyle").value = "";
    document.getElementById("filterBusSlot").value = "";
    document.getElementById("filterBusRating").value = "";
    fetchAndRenderBuses();
  });

  fetchAndRenderBuses();
});
