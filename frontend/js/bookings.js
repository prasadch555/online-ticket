/**
 * Passenger booking history, filter tabs, cancellation, PDF ticket download, and reviews.
 */
document.addEventListener("DOMContentLoaded", async () => {
  const user = await VHAuth.hydrateSession("bookings");
  if (!user || user.role !== "passenger") {
    window.location.href = "/login.html";
    return;
  }

  let activeFilter = VHApi.getParam("filter") || "all";
  const revModal = new bootstrap.Modal(document.getElementById("reviewModal"));

  document.querySelectorAll("#bookingFilterTabs .nav-link").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.filter === activeFilter);
    btn.addEventListener("click", () => {
      document.querySelectorAll("#bookingFilterTabs .nav-link").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeFilter = btn.dataset.filter;
      loadBookings();
    });
  });

  document.getElementById("bookingServiceFilter").addEventListener("change", loadBookings);

  async function loadBookings() {
    const stype = document.getElementById("bookingServiceFilter").value;
    const container = document.getElementById("bookingsContainer");
    container.innerHTML = `<div class="vh-card p-4 text-center text-muted">Loading bookings...</div>`;
    try {
      const data = await VHApi.request(
        `/api/bookings?filter=${encodeURIComponent(activeFilter)}&service_type=${encodeURIComponent(stype)}`
      );
      if (!data.bookings || data.bookings.length === 0) {
        container.innerHTML = `<div class="vh-card p-4 text-center text-muted">No bookings found in this view. <a href="/index.html">Explore trips</a></div>`;
        return;
      }

      container.innerHTML = data.bookings
        .map((b) => {
          const jd = b.journey_details || {};
          const route =
            b.service_type === "hotel"
              ? `${VHApi.escapeHtml(jd.destination)} (${VHApi.escapeHtml(jd.check_in)} → ${VHApi.escapeHtml(jd.check_out)})`
              : `${VHApi.escapeHtml(jd.from)} → ${VHApi.escapeHtml(jd.to)} (${VHApi.escapeHtml(jd.date)})`;
          const badgeClass =
            b.booking_status === "Confirmed"
              ? "bg-success-subtle text-success"
              : b.booking_status === "Cancelled"
              ? "bg-danger-subtle text-danger"
              : "bg-warning-subtle text-warning";

          return `
          <div class="vh-card p-3 p-md-4">
            <div class="row g-3 align-items-center">
              <div class="col-md-5">
                <div class="d-flex align-items-center gap-2 mb-1">
                  <span class="badge bg-primary-subtle text-primary text-uppercase">${VHApi.escapeHtml(b.service_type)}</span>
                  <span class="fw-bold text-primary small">${VHApi.escapeHtml(b.booking_id)}</span>
                </div>
                <h5 class="fw-bold mb-1">${VHApi.escapeHtml(b.provider_name)}</h5>
                <div class="small text-muted">${route}</div>
                <div class="small text-muted mt-1"><strong>Seats/Rooms:</strong> ${VHApi.escapeHtml((b.selected_items || []).join(", "))}</div>
              </div>
              <div class="col-md-3">
                <div class="fs-5 fw-bold text-dark">${VHApi.formatINR(b.total_amount)}</div>
                <span class="badge ${badgeClass}">${VHApi.escapeHtml(b.booking_status)}</span>
                <div class="small text-muted mt-1">Payment: ${VHApi.escapeHtml(b.payment_status)}</div>
              </div>
              <div class="col-md-4 d-flex flex-wrap gap-2 justify-content-md-end">
                ${
                  b.booking_status === "Pending Payment"
                    ? `<a href="/payment.html?booking_id=${encodeURIComponent(b.booking_id)}" class="btn btn-sm vh-btn-primary">Complete Payment</a>`
                    : `<a href="/api/bookings/${encodeURIComponent(b.booking_id)}/ticket" class="btn btn-sm btn-outline-primary"><i class="bi bi-file-earmark-pdf me-1"></i>PDF Ticket</a>`
                }
                ${
                  b.booking_status === "Confirmed"
                    ? `<button class="btn btn-sm btn-outline-secondary review-btn" data-type="${VHApi.escapeHtml(b.service_type)}" data-id="${VHApi.escapeHtml(b.service_id)}">Review</button>`
                    : ""
                }
                ${
                  b.booking_status !== "Cancelled"
                    ? `<button class="btn btn-sm btn-outline-danger cancel-btn" data-booking-id="${VHApi.escapeHtml(b.booking_id)}">Cancel</button>`
                    : ""
                }
              </div>
            </div>
          </div>`;
        })
        .join("");

      document.querySelectorAll(".cancel-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!confirm(`Cancel booking ${btn.dataset.bookingId}?`)) return;
          try {
            await VHApi.request(`/api/bookings/${encodeURIComponent(btn.dataset.bookingId)}/cancel`, {
              method: "POST",
            });
            VHApi.showToast("Booking cancelled successfully.", "success");
            loadBookings();
          } catch (err) {
            VHApi.showToast(err.message, "danger");
          }
        });
      });

      document.querySelectorAll(".review-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          document.getElementById("revServiceType").value = btn.dataset.type;
          document.getElementById("revServiceId").value = btn.dataset.id;
          revModal.show();
        });
      });
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger">${VHApi.escapeHtml(err.message)}</div>`;
    }
  }

  document.getElementById("reviewForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await VHApi.request("/api/reviews", {
        method: "POST",
        body: {
          service_type: document.getElementById("revServiceType").value,
          service_id: document.getElementById("revServiceId").value,
          rating: Number(document.getElementById("revRating").value),
          comment: document.getElementById("revComment").value.trim(),
        },
      });
      revModal.hide();
      e.target.reset();
      VHApi.showToast("Thank you for your review!", "success");
    } catch (err) {
      VHApi.showToast(err.message, "danger");
    }
  });

  loadBookings();
});
