/**
 * Homepage search tabs & recent reviews hydration.
 */
document.addEventListener("DOMContentLoaded", async () => {
  await VHAuth.hydrateSession("home");

  const today = VHApi.todayISO(0);
  const tomorrow = VHApi.todayISO(1);
  document.getElementById("homeBusDate").value = today;
  document.getElementById("homeTrainDate").value = today;
  document.getElementById("homeFlightDate").value = today;
  document.getElementById("homeCheckIn").value = today;
  document.getElementById("homeCheckOut").value = tomorrow;

  document.getElementById("homeBusForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const qs = new URLSearchParams(new FormData(e.target)).toString();
    window.location.href = `/bus.html?${qs}`;
  });

  document.getElementById("homeTrainForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const qs = new URLSearchParams(new FormData(e.target)).toString();
    window.location.href = `/train.html?${qs}`;
  });

  document.getElementById("homeFlightForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const qs = new URLSearchParams(new FormData(e.target)).toString();
    window.location.href = `/flight.html?${qs}`;
  });

  document.getElementById("homeHotelForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const qs = new URLSearchParams(new FormData(e.target)).toString();
    window.location.href = `/hotel.html?${qs}`;
  });

  try {
    const data = await VHApi.request("/api/reviews");
    const row = document.getElementById("homeReviewsRow");
    if (!data.reviews || data.reviews.length === 0) {
      row.innerHTML = `<div class="col-12 text-muted small">No traveler reviews yet.</div>`;
      return;
    }
    row.innerHTML = data.reviews
      .slice(0, 4)
      .map(
        (r) => `
      <div class="col-md-6 col-lg-3">
        <div class="vh-card p-3 h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <span class="badge bg-primary-subtle text-primary text-uppercase">${VHApi.escapeHtml(r.service_type)}</span>
            <span class="text-warning fw-bold small">${"★".repeat(r.rating || 5)}</span>
          </div>
          <p class="small mb-2">"${VHApi.escapeHtml(r.comment)}"</p>
          <div class="small text-muted fw-semibold">— ${VHApi.escapeHtml(r.passenger_name)}</div>
        </div>
      </div>`
      )
      .join("");
  } catch (_err) {
    // Non-blocking
  }
});
