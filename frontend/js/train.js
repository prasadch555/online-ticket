/**
 * Train search, class comparison, and demonstration reservation workflow.
 */
document.addEventListener("DOMContentLoaded", async () => {
  await VHAuth.hydrateSession("train");

  const srcInput = document.getElementById("trainSource");
  const destInput = document.getElementById("trainDest");
  const dateInput = document.getElementById("trainDate");
  const classInput = document.getElementById("trainClass");

  srcInput.value = VHApi.getParam("source") || "";
  destInput.value = VHApi.getParam("destination") || "";
  dateInput.value = VHApi.getParam("date") || VHApi.todayISO(0);
  if (VHApi.getParam("travel_class")) classInput.value = VHApi.getParam("travel_class");

  try {
    const meta = await VHApi.request("/api/trains/meta");
    document.getElementById("trainStationList").innerHTML = (meta.stations || [])
      .map((s) => `<option value="${VHApi.escapeHtml(s)}"></option>`)
      .join("");
  } catch (_e) {}

  let activeTrain = null;
  const modal = new bootstrap.Modal(document.getElementById("trainBookModal"));

  async function searchTrains() {
    const params = new URLSearchParams({
      source: srcInput.value.trim(),
      destination: destInput.value.trim(),
      date: dateInput.value.trim(),
      travel_class: classInput.value,
      sort: document.getElementById("trainSort").value,
    });
    const container = document.getElementById("trainResultsContainer");
    container.innerHTML = `<div class="vh-card p-4 text-center text-muted">Searching train schedules...</div>`;
    try {
      const data = await VHApi.request(`/api/trains/search?${params.toString()}`);
      document.getElementById("trainResultsCount").textContent = `${data.count} demonstration train(s) found`;
      if (!data.trains || data.trains.length === 0) {
        container.innerHTML = `<div class="vh-card p-4 text-center text-muted">No matching trains found. Clear station filters to view all demonstration corridors.</div>`;
        return;
      }

      container.innerHTML = data.trains
        .map((tr) => {
          const classCards = Object.entries(tr.classes || {})
            .map(
              ([code, info]) => `
            <button type="button" class="btn btn-outline-primary btn-sm text-start train-class-btn"
              data-train-id="${tr._id}" data-class="${VHApi.escapeHtml(code)}" ${info.available_seats < 1 ? "disabled" : ""}>
              <div class="fw-bold">${VHApi.escapeHtml(code)} · ${VHApi.formatINR(info.fare)}</div>
              <div class="small text-success">${info.available_seats} Demo Seats</div>
            </button>`
            )
            .join("");

          return `
          <div class="vh-card vh-card-hover p-3 p-md-4">
            <div class="row g-3 align-items-center">
              <div class="col-lg-4">
                <span class="badge bg-primary-subtle text-primary mb-1">${VHApi.escapeHtml(tr.train_number)}</span>
                <h5 class="fw-bold mb-1">${VHApi.escapeHtml(tr.train_name)}</h5>
                <div class="small text-muted">${tr.runs_daily ? "Runs Daily (Demo)" : VHApi.escapeHtml(tr.journey_date)}</div>
              </div>
              <div class="col-lg-4">
                <div class="d-flex justify-content-between align-items-center">
                  <div>
                    <div class="fs-5 fw-bold">${VHApi.escapeHtml(tr.departure_time)}</div>
                    <div class="small text-muted">${VHApi.escapeHtml(tr.source_station)}</div>
                  </div>
                  <div class="text-center px-2">
                    <div class="small text-muted">${VHApi.escapeHtml(tr.duration)}</div>
                    <div class="border-top border-primary my-1"></div>
                  </div>
                  <div class="text-end">
                    <div class="fs-5 fw-bold">${VHApi.escapeHtml(tr.arrival_time)}</div>
                    <div class="small text-muted">${VHApi.escapeHtml(tr.destination_station)}</div>
                  </div>
                </div>
              </div>
              <div class="col-lg-4">
                <div class="d-flex flex-wrap gap-2 justify-content-lg-end">${classCards}</div>
              </div>
            </div>
          </div>`;
        })
        .join("");

      document.querySelectorAll(".train-class-btn").forEach((btn) => {
        btn.addEventListener("click", () => openTrainModal(btn.dataset.trainId, btn.dataset.class));
      });
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger">${VHApi.escapeHtml(err.message)}</div>`;
    }
  }

  async function openTrainModal(trainId, preferredClass) {
    document.getElementById("trainModalError").classList.add("d-none");
    const data = await VHApi.request(`/api/trains/${trainId}`);
    activeTrain = data.train;
    document.getElementById("trainSummaryBox").innerHTML = `
      <strong>${VHApi.escapeHtml(activeTrain.train_name)} (${VHApi.escapeHtml(activeTrain.train_number)})</strong><br/>
      ${VHApi.escapeHtml(activeTrain.source_station)} (${activeTrain.departure_time}) &rarr;
      ${VHApi.escapeHtml(activeTrain.destination_station)} (${activeTrain.arrival_time}) | Date: ${VHApi.escapeHtml(dateInput.value || VHApi.todayISO(0))}
    `;

    const sel = document.getElementById("trainModalClass");
    sel.innerHTML = Object.entries(activeTrain.classes || {})
      .map(
        ([code, info]) =>
          `<option value="${VHApi.escapeHtml(code)}" ${code === preferredClass ? "selected" : ""}>${VHApi.escapeHtml(
            info.label || code
          )} - ${VHApi.formatINR(info.fare)} (${info.available_seats} avail)</option>`
      )
      .join("");

    renderTrainPassengers();
    modal.show();
  }

  function renderTrainPassengers() {
    const count = Math.max(1, Math.min(6, Number(document.getElementById("trainModalPaxCount").value || 1)));
    const selClass = document.getElementById("trainModalClass").value;
    const fare = Number((activeTrain.classes[selClass] || {}).fare || 0);
    document.getElementById("trainModalTotal").textContent = `Total Fare: ${VHApi.formatINR(fare * count)}`;

    const user = VHAuth.getUser();
    const box = document.getElementById("trainPassengerInputs");
    box.innerHTML = Array.from({ length: count })
      .map(
        (_, i) => `
      <div class="row g-2 p-2 bg-light rounded">
        <div class="col-6">
          <input type="text" class="form-control form-control-sm tr-pax-name" placeholder="Passenger ${i + 1} Full Name" value="${
            i === 0 && user ? VHApi.escapeHtml(user.full_name || "") : ""
          }" required />
        </div>
        <div class="col-3">
          <input type="number" class="form-control form-control-sm tr-pax-age" placeholder="Age" value="28" min="1" max="110" required />
        </div>
        <div class="col-3">
          <select class="form-select form-select-sm tr-pax-gender">
            <option value="Male">Male</option>
            <option value="Female">Female</option>
            <option value="Other">Other</option>
          </select>
        </div>
      </div>`
      )
      .join("");
  }

  document.getElementById("trainModalClass").addEventListener("change", renderTrainPassengers);
  document.getElementById("trainModalPaxCount").addEventListener("change", renderTrainPassengers);

  document.getElementById("confirmTrainBookingBtn").addEventListener("click", async () => {
    const errBox = document.getElementById("trainModalError");
    errBox.classList.add("d-none");
    const user = VHAuth.getUser();
    if (!user || user.role !== "passenger") {
      window.location.href = `/login.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
      return;
    }

    const names = [...document.querySelectorAll(".tr-pax-name")];
    const ages = [...document.querySelectorAll(".tr-pax-age")];
    const genders = [...document.querySelectorAll(".tr-pax-gender")];
    const passengers = names.map((el, i) => ({
      name: el.value.trim(),
      age: Number(ages[i].value || 25),
      gender: genders[i].value,
    }));

    if (passengers.some((p) => p.name.length < 2)) {
      errBox.textContent = "Please provide valid names for all passengers.";
      errBox.classList.remove("d-none");
      return;
    }

    try {
      const res = await VHApi.request("/api/bookings", {
        method: "POST",
        body: {
          service_type: "train",
          service_id: activeTrain._id,
          travel_class: document.getElementById("trainModalClass").value,
          journey_date: dateInput.value || VHApi.todayISO(0),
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

  document.getElementById("trainSearchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    searchTrains();
  });
  document.getElementById("trainSort").addEventListener("change", searchTrains);

  searchTrains();
});
