/* Munchzy · live order tracking
   Polls the status API, moves the little scooter and keeps the timeline fresh. */

(function () {
  "use strict";

  const root = document.getElementById("trackRoot");
  if (!root) return;

  const M = (window.MUNCHZY = window.MUNCHZY || {});
  const $ = (selector, scope = root) => scope.querySelector(selector);
  const $$ = (selector, scope = root) => Array.from(scope.querySelectorAll(selector));

  const statusUrl = root.getAttribute("data-status-url");
  const orderId = root.getAttribute("data-order-id");
  if (!statusUrl) return;

  const STEPS = ["placed", "accepted", "preparing", "out_for_delivery", "delivered"];
  const TITLES = {
    placed: "Your order is in!",
    accepted: "The kitchen accepted it.",
    preparing: "Your food is being cooked.",
    out_for_delivery: "Your food is on its way!",
    delivered: "Delivered. Enjoy your meal!",
    cancelled: "This order was cancelled.",
  };
  const NOTES = {
    placed: "We've sent your order to the restaurant.",
    accepted: "The kitchen has started on your order.",
    preparing: "Fresh ingredients, hot pans, happy noises.",
    out_for_delivery: "Your delivery partner is riding to you.",
    delivered: "Thanks for ordering with Munchzy. Bon appétit!",
    cancelled: "This order was stopped before delivery.",
  };

  const statusLabel = $("[data-status-label]");
  const statusTitle = $("[data-status-title]");
  const statusNote = $("[data-status-note]");
  const scooterScene = $("[data-scooter-scene]");
  const scooter = scooterScene ? $(".scooter-emoji", scooterScene) : null;
  const timeline = $("[data-event-timeline]");
  const refreshBtn = $("[data-track-refresh]");
  const cancelButton = $("[data-cancel-button]");
  const cancelForm = $("[data-cancel-form]");
  const reviewCta = $("[data-review-cta]");
  const liveLabel = $(".tracking-live");

  const partnerName = $(".partner-row strong");
  const partnerPhone = $(".partner-row div > span");
  const partnerAvatar = $(".partner-avatar");

  let currentStatus = null;
  let timer = null;
  let stopped = false;
  let failures = 0;

  function setText(node, text) {
    if (node && text != null) node.textContent = text;
  }

  function progressFor(index) {
    if (index < 0) return 0;
    return Math.min(index * 25, 100);
  }

  function renderSteps(status, index) {
    const cancelled = status === "cancelled";
    $$("[data-step]").forEach((node) => {
      const step = node.getAttribute("data-step");
      const stepIndex = STEPS.indexOf(step);
      node.classList.toggle("is-done", !cancelled && stepIndex < index);
      node.classList.toggle("is-current", !cancelled && stepIndex === index);
      node.classList.toggle("is-skipped", cancelled);
    });
  }

  function renderTimeline(events) {
    if (!timeline || !events) return;
    timeline.innerHTML = "";
    events.forEach((event, position) => {
      const item = document.createElement("li");
      if (position === events.length - 1) item.classList.add("is-latest");

      const dot = document.createElement("span");
      dot.className = "event-dot";

      const body = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = event.note || event.label || event.status;
      const when = document.createElement("span");
      when.textContent = event.friendly_time || event.created_at || "";

      body.append(title, when);
      item.append(dot, body);
      timeline.appendChild(item);
    });

    const counter = $(".track-card-head span");
    if (counter) {
      counter.textContent = events.length + " update" + (events.length === 1 ? "" : "s");
    }
  }

  function applyStatus(data) {
    const changed = currentStatus !== null && currentStatus !== data.status;
    currentStatus = data.status;

    setText(statusLabel, data.status_label);
    setText(statusTitle, TITLES[data.status] || data.status_label);
    setText(
      statusNote,
      (data.events && data.events.length && data.events[data.events.length - 1].note) ||
        NOTES[data.status] ||
        ""
    );

    renderSteps(data.status, data.current_index);
    renderTimeline(data.events);

    if (scooter) {
      scooter.style.setProperty("--track-progress", progressFor(data.current_index) + "%");
      scooter.style.left = "calc(4% + " + progressFor(data.current_index) * 0.82 + "%)";
      if (data.status === "out_for_delivery") {
        scooterScene.classList.add("is-riding");
      } else {
        scooterScene.classList.remove("is-riding");
      }
    }

    if (data.partner) {
      setText(partnerName, data.partner.name || "Partner being assigned");
      setText(partnerPhone, data.partner.phone || "—");
      if (partnerAvatar && data.partner.name) {
        partnerAvatar.textContent = data.partner.name
          .split(/\s+/)
          .map((part) => part[0])
          .join("")
          .slice(0, 2)
          .toUpperCase();
      }
    }

    if (cancelForm) cancelForm.hidden = !data.can_cancel;
    else if (cancelButton) cancelButton.hidden = !data.can_cancel;

    if (reviewCta) {
      reviewCta.classList.toggle("hidden", !data.can_review);
      if (data.review_url) reviewCta.setAttribute("href", data.review_url);
    }

    if (data.status === "delivered" || data.status === "cancelled") {
      stopped = true;
      window.clearTimeout(timer);
      setText(liveLabel, data.status === "delivered" ? "Order complete" : "Order closed");
    }

    if (changed && (data.status === "out_for_delivery" || data.status === "delivered")) {
      M.toast(TITLES[data.status], data.status === "delivered" ? "success" : "info", 4000);
    }
  }

  async function refresh(manual) {
    if (!statusUrl || (stopped && !manual)) return;
    try {
      const response = await fetch(statusUrl, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (response.status === 402) {
        const data = await response.json().catch(() => ({}));
        window.location.href = data.payment_url || "/orders/" + orderId + "/payment";
        return;
      }
      if (response.status === 401) {
        window.location.href = (M.loginUrl || "/auth/login");
        return;
      }
      if (!response.ok) throw new Error("status request failed");
      const data = await response.json();
      failures = 0;
      if (!data.ok) throw new Error(data.error || "status request failed");
      applyStatus(data);
      if (manual) M.toast("Tracking refreshed.", "info", 1600);
    } catch (error) {
      failures += 1;
      if (manual) M.toast("Couldn't refresh right now. We'll keep trying.", "error", 2600);
      if (failures >= 4) {
        window.clearTimeout(timer);
        timer = window.setInterval(() => refresh(false), 20000);
      }
    }
  }

  function schedule() {
    window.clearTimeout(timer);
    if (stopped) return;
    timer = window.setTimeout(async () => {
      await refresh(false);
      schedule();
    }, 6500);
  }

  if (refreshBtn) {
    refreshBtn.addEventListener("click", () => {
      stopped = false;
      refresh(true);
      schedule();
    });
  }

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") refresh(false);
  });

  refresh(false);
  schedule();
})();
