/**
 * Hotel search, room comparison, nights/rooms calculation, and reservation workflow.
 */
document.addEventListener("DOMContentLoaded", async () => {
  await VHAuth.hydrateSession("hotel");

  const destInput = document.getElementById("htDest");
  const checkInInput = document.getElementById("htCheckIn");
  const checkOutInput = document.getElementById("htCheckOut");
  const guestsInput = document.getElementById("htGuests");
  const roomsInput = document.getElementById("htRooms");

  destInput.value = VHApi.getParam("destination") || "";
  checkInInput.value = VHApi.getParam("check_in") || VHApi.todayISO(0);
  checkOutInput.value = VHApi.getParam("check_out") || VHApi.todayISO(2);
  guestsInput.value = VHApi.getParam("guests") || "2";
  roomsInput.value = VHApi.getParam("rooms") || "1";

  try {
    const meta = await VHApi.request("/api/hotels/meta");
    document.getElementById("hotelDestList").innerHTML = (meta.destinations || [])
      .map((d) => `<option value="${VHApi.escapeHtml(d)}"></option>`)
      .join("");
  } catch (_e) {}

  let activeHotel = null;
  const modal = new bootstrap.Modal(document.getElementById("hotelBookModal"));

  function computeNights() {
    const d1 = new Date(checkInInput.value);
    const d2 = new Date(checkOutInput.value);
    const diff = Math.round((d2 - d1) / (1000 * 60 * 60 * 24));
    return diff > 0 ? diff : 1;
  }

  async function searchHotels() {
    const params = new URLSearchParams({
      destination: destInput.value.trim(),
      rooms: roomsInput.value || "1",
      min_rating: document.getElementById("htRatingFilter").value,
      sort: document.getElementById("htSort").value,
    });
    const container = document.getElementById("htResultsContainer");
    container.innerHTML = `<div class="col-12 text-center text-muted py-4">Loading demonstration hotels...</div>`;
    try {
      const data = await VHApi.request(`/api/hotels/search?${params.toString()}`);
      const nights = computeNights();
      const rooms = Math.max(1, Number(roomsInput.value || 1));
      document.getElementById("htResultsCount").textContent = `${data.count} hotel(s) found for ${nights} night(s), ${rooms} room(s)`;

      if (!data.hotels || data.hotels.length === 0) {
        container.innerHTML = `<div class="col-12"><div class="vh-card p-4 text-center text-muted">No hotels matched your criteria. Try clearing the destination filter.</div></div>`;
        return;
      }

      container.innerHTML = data.hotels
        .map((h) => {
          const minRate = Math.min(...(h.room_types || []).map((r) => Number(r.price_per_night || 0)));
          const facilitiesHtml = (h.facilities || [])
            .slice(0, 4)
            .map((f) => `<span class="badge bg-light text-dark border me-1 mb-1">${VHApi.escapeHtml(f)}</span>`)
            .join("");
          const roomLines = (h.room_types || [])
            .map(
              (r) =>
                `<div class="d-flex justify-content-between small"><span>${VHApi.escapeHtml(r.type)} (${r.available_rooms} left)</span><span class="fw-semibold">${VHApi.formatINR(r.price_per_night)}/night</span></div>`
            )
            .join("");

          return `
          <div class="col-md-6">
            <div class="vh-card vh-card-hover overflow-hidden h-100 d-flex flex-column">
              <img src="${VHApi.escapeHtml(h.image_url || "/images/hotel-bengaluru.svg")}" alt="${VHApi.escapeHtml(h.name)}" style="height: 190px; object-fit: cover;" />
              <div class="p-3 p-md-4 flex-grow-1 d-flex flex-column">
                <div class="d-flex justify-content-between align-items-start mb-1">
                  <h5 class="fw-bold mb-0">${VHApi.escapeHtml(h.name)}</h5>
                  <span class="badge bg-success-subtle text-success"><i class="bi bi-star-fill me-1"></i>${h.rating}</span>
                </div>
                <div class="small text-muted mb-2"><i class="bi bi-geo-alt me-1"></i>${VHApi.escapeHtml(h.location)}, ${VHApi.escapeHtml(h.destination)}</div>
                <div class="mb-3">${facilitiesHtml}</div>
                <div class="p-2 bg-light rounded mb-3">${roomLines}</div>
                <div class="mt-auto d-flex justify-content-between align-items-center pt-2 border-top">
                  <div>
                    <div class="fs-5 fw-bold text-primary">${VHApi.formatINR(minRate * rooms * nights)}</div>
                    <div class="small text-muted">${nights} night(s) · ${rooms} room(s)</div>
                  </div>
                  <button class="btn vh-btn-primary select-hotel-btn" data-hotel-id="${h._id}">Select Room</button>
                </div>
              </div>
            </div>
          </div>`;
        })
        .join("");

      document.querySelectorAll(".select-hotel-btn").forEach((btn) => {
        btn.addEventListener("click", () => openHotelModal(btn.dataset.hotelId));
      });
    } catch (err) {
      container.innerHTML = `<div class="col-12"><div class="alert alert-danger">${VHApi.escapeHtml(err.message)}</div></div>`;
    }
  }

  async function openHotelModal(hotelId) {
    document.getElementById("htModalError").classList.add("d-none");
    const data = await VHApi.request(`/api/hotels/${hotelId}`);
    activeHotel = data.hotel;
    document.getElementById("htModalTitle").textContent = activeHotel.name;
    document.getElementById("htSummaryBox").innerHTML = `
      <strong>${VHApi.escapeHtml(activeHotel.destination)}</strong> · ${VHApi.escapeHtml(activeHotel.location)}<br/>
      Check-In: <strong>${VHApi.escapeHtml(checkInInput.value)}</strong> | Check-Out: <strong>${VHApi.escapeHtml(checkOutInput.value)}</strong>
    `;

    const sel = document.getElementById("htRoomSelect");
    sel.innerHTML = (activeHotel.room_types || [])
      .map(
        (r) =>
          `<option value="${VHApi.escapeHtml(r.type)}" data-price="${r.price_per_night}" ${
            r.available_rooms < 1 ? "disabled" : ""
          }>${VHApi.escapeHtml(r.type)} - ${VHApi.formatINR(r.price_per_night)}/night (${r.available_rooms} rooms left)</option>`
      )
      .join("");

    document.getElementById("htModalRooms").value = roomsInput.value || "1";
    const user = VHAuth.getUser();
    if (user && user.full_name) {
      document.getElementById("htGuestName").value = user.full_name;
    }
    recalcHotelCost();
    modal.show();
  }

  function recalcHotelCost() {
    const nights = computeNights();
    document.getElementById("htModalNights").value = `${nights} night(s)`;
    const sel = document.getElementById("htRoomSelect");
    const opt = sel.options[sel.selectedIndex];
    const rate = Number((opt && opt.dataset.price) || 0);
    const rooms = Math.max(1, Number(document.getElementById("htModalRooms").value || 1));
    document.getElementById("htModalTotal").textContent = `Total Stay Cost: ${VHApi.formatINR(rate * rooms * nights)}`;
  }

  document.getElementById("htRoomSelect").addEventListener("change", recalcHotelCost);
  document.getElementById("htModalRooms").addEventListener("change", recalcHotelCost);

  document.getElementById("confirmHotelBookingBtn").addEventListener("click", async () => {
    const errBox = document.getElementById("htModalError");
    errBox.classList.add("d-none");

    const user = VHAuth.getUser();
    if (!user || user.role !== "passenger") {
      window.location.href = `/login.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
      return;
    }

    const guestName = document.getElementById("htGuestName").value.trim();
    if (guestName.length < 2) {
      errBox.textContent = "Please enter the primary guest name.";
      errBox.classList.remove("d-none");
      return;
    }

    try {
      const res = await VHApi.request("/api/bookings", {
        method: "POST",
        body: {
          service_type: "hotel",
          service_id: activeHotel._id,
          room_type: document.getElementById("htRoomSelect").value,
          check_in: checkInInput.value,
          check_out: checkOutInput.value,
          rooms_count: Number(document.getElementById("htModalRooms").value || 1),
          guests_count: Number(guestsInput.value || 1),
          passengers: [{ name: guestName }],
        },
      });
      modal.hide();
      window.location.href = `/payment.html?booking_id=${encodeURIComponent(res.booking.booking_id)}`;
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("d-none");
    }
  });

  document.getElementById("hotelSearchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    searchHotels();
  });
  document.getElementById("htRatingFilter").addEventListener("change", searchHotels);
  document.getElementById("htSort").addEventListener("change", searchHotels);

  searchHotels();
});
