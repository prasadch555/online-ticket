/**
 * Administrator Control Center: Dashboard KPIs, Reports, Inventory CRUD, Passenger & Booking Management.
 */
document.addEventListener("DOMContentLoaded", async () => {
  const user = await VHAuth.hydrateSession("admin");
  if (!user || user.role !== "admin") {
    window.location.href = "/admin_login.html";
    return;
  }
  document.getElementById("adminIdentityBadge").textContent = `Admin: ${user.email}`;
  document.getElementById("newBusDate").value = VHApi.todayISO(0);

  async function loadOverview() {
    const [dash, rep] = await Promise.all([
      VHApi.request("/api/admin/dashboard"),
      VHApi.request("/api/admin/reports"),
    ]);

    const m = dash.metrics;
    document.getElementById("admPassengers").textContent = m.total_passengers;
    document.getElementById("admBookings").textContent = m.total_bookings;
    document.getElementById("admVerifiedRev").textContent = VHApi.formatINR(m.verified_payment_revenue);
    document.getElementById("admSimRev").textContent = VHApi.formatINR(m.simulated_demo_revenue);
    document.getElementById("admBusCount").textContent = m.bus_bookings;
    document.getElementById("admTrainCount").textContent = m.train_bookings;
    document.getElementById("admFlightCount").textContent = m.flight_bookings;
    document.getElementById("admHotelCount").textContent = m.hotel_reservations;

    document.getElementById("admRecentBody").innerHTML =
      (dash.recent_bookings || [])
        .map(
          (b) => `
      <tr>
        <td class="fw-semibold text-primary">${VHApi.escapeHtml(b.booking_id)}</td>
        <td>${VHApi.escapeHtml(b.passenger_name)}</td>
        <td class="text-uppercase">${VHApi.escapeHtml(b.service_type)}</td>
        <td>${VHApi.formatINR(b.total_amount)}</td>
        <td>${VHApi.escapeHtml(b.booking_status)}</td>
        <td>${VHApi.escapeHtml(b.payment_status)}</td>
      </tr>`
        )
        .join("") || `<tr><td colspan="6" class="text-center text-muted">No bookings yet.</td></tr>`;

    document.getElementById("admServiceStats").innerHTML = Object.entries(rep.service_stats || {})
      .map(
        ([mode, st]) => `
      <div class="d-flex justify-content-between border-bottom pb-1">
        <span class="text-uppercase fw-semibold">${mode}</span>
        <span>${st.count} total (${st.confirmed} confirmed) · <strong>${VHApi.formatINR(st.amount)}</strong></span>
      </div>`
      )
      .join("");

    const dailyRows = (rep.daily_bookings || [])
      .slice(0, 5)
      .map((d) => `<div>${d.date}: <strong>${d.count}</strong> bookings (${VHApi.formatINR(d.amount)})</div>`)
      .join("");
    const monthlyRows = (rep.monthly_bookings || [])
      .slice(0, 3)
      .map((mo) => `<div>${mo.month}: <strong>${mo.count}</strong> bookings (${VHApi.formatINR(mo.amount)})</div>`)
      .join("");
    document.getElementById("admPeriodicStats").innerHTML = `
      <div class="fw-semibold mb-1">Daily Bookings</div>${dailyRows || "<div class='text-muted'>None</div>"}
      <div class="fw-semibold mt-3 mb-1">Monthly Bookings</div>${monthlyRows || "<div class='text-muted'>None</div>"}
    `;
  }

  async function loadBookings() {
    const bid = document.getElementById("admSearchBookingId").value.trim();
    const stype = document.getElementById("admFilterService").value;
    const data = await VHApi.request(
      `/api/admin/bookings?booking_id=${encodeURIComponent(bid)}&service_type=${encodeURIComponent(stype)}`
    );
    document.getElementById("admBookingsBody").innerHTML =
      (data.bookings || [])
        .map(
          (b) => `
      <tr>
        <td class="fw-semibold text-primary">${VHApi.escapeHtml(b.booking_id)}</td>
        <td>${VHApi.escapeHtml(b.passenger_name)}<br/><span class="text-muted">${VHApi.escapeHtml(b.passenger_email)}</span></td>
        <td class="text-uppercase">${VHApi.escapeHtml(b.service_type)}</td>
        <td>${VHApi.escapeHtml(b.provider_name)}</td>
        <td>${VHApi.formatINR(b.total_amount)}</td>
        <td>${VHApi.escapeHtml(b.booking_status)}</td>
        <td>${VHApi.escapeHtml(b.payment_status)}</td>
        <td>
          ${
            b.booking_status !== "Cancelled"
              ? `<button class="btn btn-xs btn-outline-danger btn-sm adm-cancel-bk" data-id="${VHApi.escapeHtml(b.booking_id)}">Cancel</button>`
              : `<span class="text-muted">-</span>`
          }
        </td>
      </tr>`
        )
        .join("") || `<tr><td colspan="8" class="text-center text-muted">No bookings found.</td></tr>`;

    document.querySelectorAll(".adm-cancel-bk").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await VHApi.request(`/api/admin/bookings/${encodeURIComponent(btn.dataset.id)}/cancel`, { method: "POST" });
        VHApi.showToast("Booking cancelled.", "success");
        loadBookings();
        loadOverview();
      });
    });
  }

  async function loadPassengers() {
    const q = document.getElementById("admPaxSearch").value.trim();
    const data = await VHApi.request(`/api/admin/passengers?q=${encodeURIComponent(q)}`);
    document.getElementById("admPassengersBody").innerHTML =
      (data.passengers || [])
        .map(
          (p) => `
      <tr>
        <td>${VHApi.escapeHtml(p.full_name)}</td>
        <td>${VHApi.escapeHtml(p.email)}</td>
        <td>${VHApi.escapeHtml(p.phone)}</td>
        <td>${VHApi.escapeHtml(p.city || "-")}</td>
        <td><span class="badge ${p.status === "active" ? "bg-success-subtle text-success" : "bg-danger-subtle text-danger"}">${VHApi.escapeHtml(p.status)}</span></td>
        <td>
          <button class="btn btn-sm btn-outline-secondary toggle-pax-btn" data-id="${p._id}" data-status="${p.status}">
            ${p.status === "active" ? "Suspend" : "Activate"}
          </button>
        </td>
      </tr>`
        )
        .join("") || `<tr><td colspan="6" class="text-center text-muted">No passengers found.</td></tr>`;

    document.querySelectorAll(".toggle-pax-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const nextStatus = btn.dataset.status === "active" ? "suspended" : "active";
        await VHApi.request(`/api/admin/passengers/${btn.dataset.id}`, {
          method: "PUT",
          body: { status: nextStatus },
        });
        VHApi.showToast(`Passenger status updated to ${nextStatus}.`, "success");
        loadPassengers();
      });
    });
  }

  async function loadBuses() {
    const data = await VHApi.request("/api/admin/buses");
    document.getElementById("admBusesBody").innerHTML = (data.buses || [])
      .map(
        (b) => `
      <tr>
        <td>${VHApi.escapeHtml(b.operator_name)}</td>
        <td>${VHApi.escapeHtml(b.from_city)} &rarr; ${VHApi.escapeHtml(b.to_city)}</td>
        <td>${VHApi.escapeHtml(b.journey_date)}</td>
        <td>${VHApi.formatINR(b.price)}</td>
        <td>${b.available_seats}</td>
        <td>
          <button class="btn btn-sm btn-outline-primary update-bus-price" data-id="${b._id}" data-price="${b.price}">Price</button>
          <button class="btn btn-sm btn-outline-danger del-bus-btn" data-id="${b._id}">Del</button>
        </td>
      </tr>`
      )
      .join("");

    document.querySelectorAll(".update-bus-price").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const np = prompt("Enter new bus ticket price (INR):", btn.dataset.price);
        if (!np) return;
        await VHApi.request(`/api/admin/buses/${btn.dataset.id}`, {
          method: "PUT",
          body: { price: Number(np) },
        });
        VHApi.showToast("Bus price updated.", "success");
        loadBuses();
      });
    });
    document.querySelectorAll(".del-bus-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await VHApi.request(`/api/admin/buses/${btn.dataset.id}`, { method: "DELETE" });
        VHApi.showToast("Bus removed.", "success");
        loadBuses();
      });
    });
  }

  async function loadTrains() {
    const data = await VHApi.request("/api/admin/trains");
    document.getElementById("admTrainsBody").innerHTML = (data.trains || [])
      .map(
        (t) => `
      <tr>
        <td class="fw-semibold">${VHApi.escapeHtml(t.train_number)}</td>
        <td>${VHApi.escapeHtml(t.train_name)}</td>
        <td>${VHApi.escapeHtml(t.source_station)} &rarr; ${VHApi.escapeHtml(t.destination_station)}</td>
        <td>${VHApi.escapeHtml(t.departure_time)} - ${VHApi.escapeHtml(t.arrival_time)}</td>
        <td>
          <button class="btn btn-sm btn-outline-danger del-train-btn" data-id="${t._id}">Delete</button>
        </td>
      </tr>`
      )
      .join("");
    document.querySelectorAll(".del-train-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await VHApi.request(`/api/admin/trains/${btn.dataset.id}`, { method: "DELETE" });
        VHApi.showToast("Train deleted.", "success");
        loadTrains();
      });
    });
  }

  async function loadFlights() {
    const data = await VHApi.request("/api/admin/flights");
    document.getElementById("admFlightsBody").innerHTML = (data.flights || [])
      .map(
        (f) => `
      <tr>
        <td class="fw-semibold">${VHApi.escapeHtml(f.flight_number)}</td>
        <td>${VHApi.escapeHtml(f.airline)}</td>
        <td>${VHApi.escapeHtml(f.departure_city)} &rarr; ${VHApi.escapeHtml(f.arrival_city)}</td>
        <td>${VHApi.formatINR(((f.classes || {}).Economy || {}).fare || 0)}</td>
        <td>
          <button class="btn btn-sm btn-outline-danger del-flight-btn" data-id="${f._id}">Delete</button>
        </td>
      </tr>`
      )
      .join("");
    document.querySelectorAll(".del-flight-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await VHApi.request(`/api/admin/flights/${btn.dataset.id}`, { method: "DELETE" });
        VHApi.showToast("Flight deleted.", "success");
        loadFlights();
      });
    });
  }

  async function loadHotels() {
    const data = await VHApi.request("/api/admin/hotels");
    document.getElementById("admHotelsBody").innerHTML = (data.hotels || [])
      .map(
        (h) => `
      <tr>
        <td class="fw-semibold">${VHApi.escapeHtml(h.name)}</td>
        <td>${VHApi.escapeHtml(h.destination)}</td>
        <td>${(h.room_types || []).map((r) => `${r.type}: ${r.available_rooms}`).join(", ")}</td>
        <td>${h.rating} ★</td>
        <td>
          <button class="btn btn-sm btn-outline-danger del-hotel-btn" data-id="${h._id}">Delete</button>
        </td>
      </tr>`
      )
      .join("");
    document.querySelectorAll(".del-hotel-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await VHApi.request(`/api/admin/hotels/${btn.dataset.id}`, { method: "DELETE" });
        VHApi.showToast("Hotel deleted.", "success");
        loadHotels();
      });
    });
  }

  // Event listeners for search & forms
  document.getElementById("admSearchBookingsBtn").addEventListener("click", loadBookings);
  document.getElementById("admPaxSearchBtn").addEventListener("click", loadPassengers);

  document.getElementById("admAddOperatorForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await VHApi.request("/api/admin/operators", {
        method: "POST",
        body: {
          name: document.getElementById("opName").value.trim(),
          contact_phone: document.getElementById("opPhone").value.trim(),
        },
      });
      e.target.reset();
      VHApi.showToast("Operator added.", "success");
    } catch (err) {
      VHApi.showToast(err.message, "danger");
    }
  });

  document.getElementById("admAddBusForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await VHApi.request("/api/admin/buses", {
        method: "POST",
        body: {
          operator_name: document.getElementById("newBusOp").value.trim(),
          from_city: document.getElementById("newBusFrom").value.trim(),
          to_city: document.getElementById("newBusTo").value.trim(),
          journey_date: document.getElementById("newBusDate").value,
          departure_time: document.getElementById("newBusDep").value.trim(),
          arrival_time: document.getElementById("newBusArr").value.trim(),
          seat_style: document.getElementById("newBusStyle").value,
          price: Number(document.getElementById("newBusPrice").value),
        },
      });
      e.target.reset();
      VHApi.showToast("Bus schedule added.", "success");
      loadBuses();
    } catch (err) {
      VHApi.showToast(err.message, "danger");
    }
  });

  document.getElementById("admAddTrainForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await VHApi.request("/api/admin/trains", {
        method: "POST",
        body: {
          train_number: document.getElementById("trNum").value.trim(),
          train_name: document.getElementById("trName").value.trim(),
          source_station: document.getElementById("trSrc").value.trim(),
          destination_station: document.getElementById("trDest").value.trim(),
          departure_time: document.getElementById("trDep").value.trim(),
          arrival_time: document.getElementById("trArr").value.trim(),
          sl_fare: Number(document.getElementById("trSlFare").value),
          ac3_fare: Number(document.getElementById("tr3aFare").value),
        },
      });
      e.target.reset();
      VHApi.showToast("Train added.", "success");
      loadTrains();
    } catch (err) {
      VHApi.showToast(err.message, "danger");
    }
  });

  document.getElementById("admAddFlightForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await VHApi.request("/api/admin/flights", {
        method: "POST",
        body: {
          airline: document.getElementById("flAirlineIn").value.trim(),
          flight_number: document.getElementById("flNumIn").value.trim(),
          departure_city: document.getElementById("flDepCityIn").value.trim(),
          arrival_city: document.getElementById("flArrCityIn").value.trim(),
          departure_time: document.getElementById("flDepTimeIn").value.trim(),
          arrival_time: document.getElementById("flArrTimeIn").value.trim(),
          economy_fare: Number(document.getElementById("flEcoFareIn").value),
        },
      });
      e.target.reset();
      VHApi.showToast("Flight added.", "success");
      loadFlights();
    } catch (err) {
      VHApi.showToast(err.message, "danger");
    }
  });

  document.getElementById("admAddHotelForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await VHApi.request("/api/admin/hotels", {
        method: "POST",
        body: {
          name: document.getElementById("htNameIn").value.trim(),
          destination: document.getElementById("htDestIn").value.trim(),
          location: document.getElementById("htLocIn").value.trim(),
          price_per_night: Number(document.getElementById("htPriceIn").value),
          available_rooms: Number(document.getElementById("htRoomsIn").value),
        },
      });
      e.target.reset();
      VHApi.showToast("Hotel added.", "success");
      loadHotels();
    } catch (err) {
      VHApi.showToast(err.message, "danger");
    }
  });

  await Promise.all([
    loadOverview(),
    loadBookings(),
    loadPassengers(),
    loadBuses(),
    loadTrains(),
    loadFlights(),
    loadHotels(),
  ]);
});
