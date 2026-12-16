/* Munchzy · partner dashboard
   Mobile sidebar and the two lightweight Chart.js panels. */

(function () {
  "use strict";

  const $ = (selector, scope = document) => scope.querySelector(selector);

  /* Mobile sidebar --------------------------------------------------------- */

  const sidebar = $("#ownerSidebar");
  const toggle = $("[data-owner-menu-toggle]");
  const scrim = $("[data-owner-menu-close]");

  function setSidebar(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("is-open", open);
    if (scrim) scrim.hidden = !open;
    if (toggle) toggle.setAttribute("aria-expanded", open ? "true" : "false");
    document.body.style.overflow = open ? "hidden" : "";
  }

  if (toggle) {
    toggle.addEventListener("click", () => setSidebar(!sidebar.classList.contains("is-open")));
  }
  if (scrim) scrim.addEventListener("click", () => setSidebar(false));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && sidebar && sidebar.classList.contains("is-open")) {
      setSidebar(false);
    }
  });
  window.addEventListener("resize", () => {
    if (window.innerWidth > 900 && sidebar && sidebar.classList.contains("is-open")) {
      setSidebar(false);
    }
  });

  /* Charts ----------------------------------------------------------------- */

  function readData() {
    const node = $("#analyticsData");
    if (!node) return null;
    try {
      return JSON.parse(node.textContent || "null");
    } catch (error) {
      return null;
    }
  }

  function palette() {
    const styles = getComputedStyle(document.documentElement);
    const pick = (name, fallback) => (styles.getPropertyValue(name) || fallback).trim();
    return {
      ink: pick("--ink", "#2b2118"),
      muted: pick("--muted", "#8a7d71"),
      line: pick("--line", "#ecdfd1"),
      card: pick("--card", "#ffffff"),
      tomato: pick("--tomato", "#e23744"),
      saffron: pick("--saffron", "#f5a623"),
      green: pick("--green", "#1e7b4d"),
      cream: pick("--cream-2", "#fdf0e2"),
      dark: document.documentElement.getAttribute("data-theme") === "dark",
    };
  }

  function money(value) {
    return "₹" + Math.round(Number(value) || 0).toLocaleString("en-IN");
  }

  function drawCharts() {
    const data = readData();
    if (!data || typeof window.Chart === "undefined") return;

    const colors = palette();
    const gridColor = colors.dark ? "rgba(255, 255, 255, 0.08)" : "rgba(74, 45, 24, 0.08)";
    Chart.defaults.font.family = "'Plus Jakarta Sans', system-ui, sans-serif";
    Chart.defaults.font.size = 11;
    Chart.defaults.color = colors.muted;

    const revenueCanvas = $("#revenueChart");
    if (revenueCanvas && data.labels) {
      const context = revenueCanvas.getContext("2d");
      const fill = context.createLinearGradient(0, 0, 0, 260);
      fill.addColorStop(0, "rgba(245, 166, 35, 0.38)");
      fill.addColorStop(1, "rgba(245, 166, 35, 0.02)");

      new Chart(context, {
        type: "line",
        data: {
          labels: data.labels,
          datasets: [
            {
              label: "Orders",
              data: data.orders || [],
              borderColor: colors.tomato,
              backgroundColor: colors.tomato,
              borderWidth: 2.5,
              pointRadius: 4,
              pointHoverRadius: 6,
              pointBackgroundColor: colors.card,
              pointBorderWidth: 2.5,
              tension: 0.38,
              yAxisID: "y",
            },
            {
              label: "Revenue",
              data: data.revenue || [],
              borderColor: colors.saffron,
              backgroundColor: fill,
              borderWidth: 2.5,
              pointRadius: 3,
              pointBackgroundColor: colors.card,
              pointBorderColor: colors.saffron,
              pointBorderWidth: 2,
              fill: true,
              tension: 0.38,
              yAxisID: "y1",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: "index", intersect: false },
          animation: { duration: 700 },
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: colors.dark ? "#2b2118" : "#2b2118",
              titleColor: "#fff8f1",
              bodyColor: "#f3e7db",
              padding: 10,
              cornerRadius: 10,
              callbacks: {
                label(context) {
                  if (context.dataset.label === "Revenue") {
                    return " Revenue: " + money(context.parsed.y);
                  }
                  return " Orders: " + context.parsed.y;
                },
              },
            },
          },
          scales: {
            x: {
              grid: { display: false },
              border: { display: false },
              ticks: { maxRotation: 0, autoSkipPadding: 12 },
            },
            y: {
              beginAtZero: true,
              position: "left",
              grid: { color: gridColor, drawTicks: false },
              border: { display: false },
              ticks: { precision: 0, padding: 6 },
            },
            y1: {
              beginAtZero: true,
              position: "right",
              grid: { display: false },
              border: { display: false },
              ticks: {
                padding: 6,
                callback(value) {
                  const amount = Number(value);
                  if (amount >= 1000) {
                    const thousands = (amount / 1000).toFixed(1).replace(/\.0$/, "");
                    return "₹" + thousands + "k";
                  }
                  return "₹" + amount;
                },
              },
            },
          },
        },
      });
    }

    const dishesCanvas = $("#dishesChart");
    if (dishesCanvas && Array.isArray(data.dishLabels) && data.dishLabels.length) {
      const swatches = [
        colors.tomato,
        colors.saffron,
        colors.green,
        "#8b5cf6",
        "#0ea5e9",
        "#f472b6",
        "#a3560d",
        "#64748b",
      ];
      new Chart(dishesCanvas.getContext("2d"), {
        type: "doughnut",
        data: {
          labels: data.dishLabels,
          datasets: [
            {
              data: data.dishQty || [],
              backgroundColor: data.dishLabels.map((_, index) => swatches[index % swatches.length]),
              borderColor: colors.card,
              borderWidth: 3,
              hoverOffset: 8,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "62%",
          animation: { duration: 700 },
          plugins: {
            legend: {
              position: "bottom",
              labels: {
                boxWidth: 9,
                boxHeight: 9,
                usePointStyle: true,
                pointStyle: "circle",
                padding: 10,
                font: { size: 10 },
              },
            },
            tooltip: {
              backgroundColor: "#2b2118",
              titleColor: "#fff8f1",
              bodyColor: "#f3e7db",
              padding: 10,
              cornerRadius: 10,
              callbacks: {
                label(context) {
                  return " " + context.label + ": " + context.parsed + " sold";
                },
              },
            },
          },
        },
      });
    }
  }

  function boot() {
    if (document.getElementById("analyticsData")) {
      const attempt = (tries) => {
        if (typeof window.Chart !== "undefined") {
          drawCharts();
        } else if (tries > 0) {
          window.setTimeout(() => attempt(tries - 1), 150);
        }
      };
      attempt(20);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
