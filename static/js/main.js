/* Munchzy · shared front-end behaviour
   Theme, navigation, live search, cart drawer, favourites and toasts. */

(function () {
  "use strict";

  const M = (window.MUNCHZY = window.MUNCHZY || {});
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  M.csrfToken =
    M.csrfToken ||
    ($('meta[name="csrf-token"]') && $('meta[name="csrf-token"]').content) ||
    "";

  const fallbackImage = M.staticFallback || "/static/images/fallback-food.svg";

  function inr(value) {
    const number = Math.round(Number(value) || 0);
    return "₹" + number.toLocaleString("en-IN");
  }

  async function api(url, options = {}) {
    const headers = Object.assign(
      { Accept: "application/json" },
      options.body ? { "Content-Type": "application/json" } : {},
      { "X-CSRF-Token": M.csrfToken },
      options.headers || {}
    );
    const response = await fetch(url, {
      credentials: "same-origin",
      ...options,
      headers,
    });
    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = { ok: false, error: "Something went wrong. Please try again." };
    }
    return { response, data };
  }

  /* Toasts ----------------------------------------------------------------- */

  const iconFor = { success: "✅", error: "⚠️", info: "💡" };

  function toast(message, category = "info", timeout = 4200) {
    const stack = $("#toastStack");
    if (!stack || !message) return;
    const node = document.createElement("div");
    node.className = "toast toast-" + category;
    node.setAttribute("role", category === "error" ? "alert" : "status");

    const icon = document.createElement("span");
    icon.className = "toast-icon";
    icon.textContent = iconFor[category] || iconFor.info;

    const text = document.createElement("span");
    text.textContent = message;

    const close = document.createElement("button");
    close.type = "button";
    close.setAttribute("aria-label", "Dismiss message");
    close.textContent = "✕";

    node.append(icon, text, close);
    stack.appendChild(node);

    const dismiss = () => {
      node.classList.add("is-out");
      window.setTimeout(() => node.remove(), 260);
    };
    close.addEventListener("click", dismiss);
    window.setTimeout(dismiss, timeout);
  }

  M.toast = toast;

  function showFlashMessages() {
    const data = $("#flashData");
    if (!data) return;
    try {
      const messages = JSON.parse(data.textContent || "[]");
      messages.forEach(([category, message]) => {
        const mapped = category === "message" ? "info" : category;
        toast(message, ["success", "error", "info"].includes(mapped) ? mapped : "info");
      });
    } catch (error) {
      /* no flash messages */
    }
  }

  /* Theme ------------------------------------------------------------------ */

  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("munchzy-theme", theme);
    } catch (error) {
      /* private mode */
    }
    $$("[data-theme-toggle] .theme-icon, [data-theme-toggle].theme-toggle").forEach((node) => {
      if (node.classList.contains("theme-toggle")) {
        node.textContent = theme === "dark" ? "☀️" : "🌙";
      } else {
        node.textContent = theme === "dark" ? "☀️" : "🌙";
      }
    });
  }

  function initTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    setTheme(current);
    $$("[data-theme-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        setTheme(next);
      });
    });
  }

  /* Header + mobile nav ---------------------------------------------------- */

  function initHeader() {
    const header = $("#siteHeader");
    if (header) {
      const onScroll = () => header.classList.toggle("is-scrolled", window.scrollY > 8);
      onScroll();
      window.addEventListener("scroll", onScroll, { passive: true });
    }

    const toggle = $("[data-mobile-toggle]");
    const nav = $("[data-mobile-nav]");
    if (toggle && nav) {
      toggle.addEventListener("click", () => {
        const open = nav.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
        nav.hidden = false;
      });
    }

    $$(".user-menu").forEach((menu) => {
      document.addEventListener("click", (event) => {
        if (!menu.contains(event.target)) menu.removeAttribute("open");
      });
    });
  }

  /* Live search suggestions ------------------------------------------------ */

  function initSearch() {
    $$("[data-search-form]").forEach((form) => {
      const input = $("[data-search-input]", form);
      const panel = $("[data-suggest]", form);
      if (!input || !panel) return;

      let timer = null;
      let controller = null;
      let activeIndex = -1;

      const close = () => {
        panel.hidden = true;
        panel.innerHTML = "";
        activeIndex = -1;
      };

      const items = () => $$("[data-suggest-link]", panel);

      const highlight = (index) => {
        const links = items();
        links.forEach((link) => link.classList.remove("is-active"));
        if (links[index]) {
          links[index].classList.add("is-active");
          links[index].scrollIntoView({ block: "nearest" });
          activeIndex = index;
        }
      };

      input.addEventListener("input", () => {
        window.clearTimeout(timer);
        const query = input.value.trim();
        if (query.length < 1) return close();
        panel.hidden = false;
        panel.innerHTML = '<div class="suggest-loader">Searching the kitchens…</div>';
        timer = window.setTimeout(async () => {
          if (controller) controller.abort();
          controller = new AbortController();
          try {
            const response = await fetch("/api/suggest?q=" + encodeURIComponent(query), {
              signal: controller.signal,
              headers: { Accept: "application/json" },
            });
            const data = await response.json();
            if (!data.ok) return close();
            renderSuggestions(panel, data);
          } catch (error) {
            if (error.name !== "AbortError") close();
          }
        }, 180);
      });

      input.addEventListener("keydown", (event) => {
        if (panel.hidden) return;
        const links = items();
        if (event.key === "ArrowDown") {
          event.preventDefault();
          highlight((activeIndex + 1) % Math.max(links.length, 1));
        } else if (event.key === "ArrowUp") {
          event.preventDefault();
          highlight((activeIndex - 1 + links.length) % Math.max(links.length, 1));
        } else if (event.key === "Enter" && activeIndex >= 0 && links[activeIndex]) {
          event.preventDefault();
          window.location.href = links[activeIndex].getAttribute("href");
        } else if (event.key === "Escape") {
          close();
        }
      });

      input.addEventListener("blur", () => window.setTimeout(close, 160));
      input.addEventListener("focus", () => {
        if (input.value.trim().length && panel.innerHTML) panel.hidden = false;
      });

      form.addEventListener("submit", close);
    });

    $$("[data-listing-search]").forEach((input) => {
      input.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") return;
        const form = $("#filtersForm");
        if (form) {
          event.preventDefault();
          form.querySelector('input[name="q"]')?.remove();
          const hidden = document.createElement("input");
          hidden.type = "hidden";
          hidden.name = "q";
          hidden.value = input.value.trim();
          form.appendChild(hidden);
          form.submit();
        }
      });
    });
  }

  function suggestGroup(label, entries) {
    if (!entries.length) return null;
    const group = document.createElement("div");
    group.className = "suggest-group";
    const caption = document.createElement("span");
    caption.className = "suggest-label";
    caption.textContent = label;
    group.appendChild(caption);
    entries.forEach((entry) => group.appendChild(entry));
    return group;
  }

  function suggestLink({ href, title, subtitle, image, price }) {
    const link = document.createElement("a");
    link.className = "suggest-item";
    link.href = href;
    link.setAttribute("data-suggest-link", "");
    const img = document.createElement("img");
    img.src = image || fallbackImage;
    img.alt = "";
    img.loading = "lazy";
    img.addEventListener("error", () => {
      img.src = fallbackImage;
    });
    const body = document.createElement("div");
    const strong = document.createElement("strong");
    strong.textContent = title;
    const small = document.createElement("small");
    small.textContent = subtitle;
    body.append(strong, small);
    link.append(img, body);
    if (price) {
      const amount = document.createElement("span");
      amount.className = "suggest-price";
      amount.textContent = price;
      link.appendChild(amount);
    }
    return link;
  }

  function renderSuggestions(panel, data) {
    panel.innerHTML = "";
    const restaurants = (data.restaurants || []).map((item) =>
      suggestLink({
        href: item.url,
        title: item.name,
        subtitle: `${item.cuisines} · ★ ${item.rating} · ${item.delivery_time} min`,
        image: item.image,
      })
    );
    const dishes = (data.dishes || []).map((item) =>
      suggestLink({
        href: item.url,
        title: item.name,
        subtitle: item.restaurant_name,
        image: item.image,
        price: inr(item.price),
      })
    );
    const groups = [suggestGroup("Restaurants", restaurants), suggestGroup("Dishes", dishes)].filter(Boolean);
    if (!groups.length) {
      panel.innerHTML = '<div class="suggest-empty">No matches yet. Try “biryani”, “pizza” or “dosa”.</div>';
      return;
    }
    groups.forEach((group) => panel.appendChild(group));
  }

  /* Favourites ------------------------------------------------------------- */

  function initFavorites() {
    document.addEventListener("click", async (event) => {
      const button = event.target.closest("[data-favorite]");
      if (!button) return;
      event.preventDefault();
      if (!M.loggedIn) {
        window.location.href = M.loginUrl || "/auth/login";
        return;
      }
      if (!M.isCustomer) return;
      const id = button.getAttribute("data-favorite");
      button.disabled = true;
      const { response, data } = await api(`/api/favorites/${id}`, { method: "POST" });
      button.disabled = false;
      if (response.status === 401) {
        window.location.href = M.loginUrl || "/auth/login";
        return;
      }
      if (!response.ok || !data.ok) {
        toast((data && data.error) || "Could not update your favourites.", "error");
        return;
      }
      const isFav = data.favorited;
      button.classList.toggle("is-fav", isFav);
      button.setAttribute("aria-pressed", isFav ? "true" : "false");
      const glyph = button.querySelector("span[aria-hidden]");
      if (glyph) glyph.textContent = isFav ? "♥" : "♡";
      const label = button.querySelector("[data-fav-label]");
      if (label) label.textContent = isFav ? "Saved" : "Save";
      button.setAttribute(
        "aria-label",
        (isFav ? "Remove from favourites" : "Add to favourites")
      );
      toast(isFav ? "Added to your favourites. 💚" : "Removed from favourites.", "success", 2200);
    });
  }

  /* Cart drawer ------------------------------------------------------------ */

  const drawer = $("#cartDrawer");
  const overlay = $(".drawer-overlay[data-cart-close]");
  let cartState = null;

  function updateCartBadges(count) {
    $$("[data-cart-count]").forEach((badge) => {
      badge.textContent = count;
      badge.hidden = !count;
      if (count) {
        badge.classList.remove("bump");
        void badge.offsetWidth;
        badge.classList.add("bump");
      }
    });
    const head = $("[data-cart-head-count]");
    if (head) head.textContent = count ? `(${count})` : "";
    M.cartCount = count;
  }

  function openDrawer() {
    if (!drawer) return;
    drawer.classList.add("is-open");
    drawer.setAttribute("aria-hidden", "false");
    drawer.removeAttribute("inert");
    if (overlay) overlay.hidden = false;
    document.body.style.overflow = "hidden";
    loadCart();
  }

  function closeDrawer() {
    if (!drawer) return;
    drawer.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    drawer.setAttribute("inert", "");
    if (overlay) overlay.hidden = true;
    document.body.style.overflow = "";
  }

  async function loadCart() {
    if (!drawer || !M.isCustomer) return;
    const body = $("[data-cart-body]", drawer);
    const foot = $("[data-cart-foot]", drawer);
    if (!body) return;
    const { response, data } = await api("/api/cart");
    if (response.status === 401) {
      closeDrawer();
      window.location.href = M.loginUrl || "/auth/login";
      return;
    }
    if (!response.ok || !data.ok) return;
    cartState = data.cart;
    renderCart(data.cart);
  }

  function renderCart(cart) {
    const body = $("[data-cart-body]", drawer);
    const foot = $("[data-cart-foot]", drawer);
    if (!body || !foot) return;
    updateCartBadges(cart.count || 0);

    if (!cart || cart.empty) {
      body.innerHTML = `
        <div class="drawer-empty">
          <span>🛍️</span>
          <h3>Your bag is empty</h3>
          <p>Add something delicious and it'll show up here.</p>
          <a class="btn btn-primary small" href="/restaurants">Browse restaurants</a>
        </div>`;
      foot.hidden = true;
      foot.innerHTML = "";
      return;
    }

    const restaurant = cart.restaurant || {};
    const items = (cart.items || [])
      .map((item) => {
        const image = item.image || fallbackImage;
        return `
        <div class="drawer-item" data-drawer-item="${item.cart_item_id}">
          <img src="${escapeAttr(image)}" alt="" loading="lazy"
               onerror="this.onerror=null;this.src='${escapeAttr(fallbackImage)}'">
          <div>
            <h4>${escapeHtml(item.name)}</h4>
            <small>${escapeHtml(item.portion)} · ${inr(item.unit_price)}</small>
          </div>
          <div class="drawer-item-right">
            <strong>${inr(item.line_total)}</strong>
            <span class="drawer-qty">
              <button type="button" data-drawer-minus aria-label="Remove one ${escapeAttr(item.name)}">−</button>
              <span>${item.quantity}</span>
              <button type="button" data-drawer-plus aria-label="Add one ${escapeAttr(item.name)}">+</button>
            </span>
          </div>
        </div>`;
      })
      .join("");

    body.innerHTML = `
      <div class="drawer-restaurant">
        <img src="${escapeAttr(restaurant.image || fallbackImage)}" alt=""
             onerror="this.onerror=null;this.src='${escapeAttr(fallbackImage)}'">
        <div>
          <strong>${escapeHtml(restaurant.name || "Your cart")}</strong>
          <span>${escapeHtml(restaurant.area || "")}${restaurant.is_open === false ? " · Closed" : ""}</span>
        </div>
      </div>
      <div class="drawer-items">${items}</div>
      ${cart.coupon && !cart.coupon_error ? `<div class="drawer-coupon"><span>🎟️ ${escapeHtml(cart.coupon.code)}</span><span>− ${inr(cart.bill.discount)}</span></div>` : ""}
      <div class="drawer-totals">
        <div><span>Item total</span><span>${inr(cart.bill.item_total)}</span></div>
        <div><span>Delivery</span><span>${cart.bill.delivery_fee === 0 ? "FREE" : inr(cart.bill.delivery_fee)}</span></div>
        <div><span>GST + platform fee</span><span>${inr(cart.bill.gst + cart.bill.platform_fee)}</span></div>
        ${cart.bill.discount ? `<div><span>Discount</span><span style="color:var(--green)">− ${inr(cart.bill.discount)}</span></div>` : ""}
        <div class="drawer-grand"><span>To pay</span><span>${inr(cart.bill.grand_total)}</span></div>
      </div>`;

    foot.hidden = false;
    foot.innerHTML = `
      ${restaurant.is_open === false
        ? '<button class="btn btn-disabled full-width" disabled>Restaurant is closed</button>'
        : `<a class="btn btn-primary full-width" href="${escapeAttr(cart.checkout_url)}">Checkout · ${inr(cart.bill.grand_total)}</a>`}
      <a class="text-btn centered" href="${escapeAttr(cart.cart_url)}">View full cart</a>
      <p class="drawer-note">Payments are simulated in this demo.</p>`;

    $$("[data-drawer-item]", body).forEach((row) => {
      const itemId = Number(row.getAttribute("data-drawer-item"));
      const item = (cart.items || []).find((entry) => entry.cart_item_id === itemId);
      if (!item) return;
      $("[data-drawer-plus]", row).addEventListener("click", () => changeItem(item, item.quantity + 1));
      $("[data-drawer-minus]", row).addEventListener("click", () => changeItem(item, item.quantity - 1));
    });

    $(".drawer-restaurant", body)?.addEventListener("click", () => {
      if (restaurant.id) window.location.href = `/restaurant/${restaurant.id}`;
    });
  }

  async function changeItem(item, quantity) {
    const { response, data } = await api("/api/cart/update", {
      method: "POST",
      body: JSON.stringify({ item_id: item.cart_item_id, quantity }),
    });
    if (!response.ok || !data.ok) {
      toast((data && data.error) || "Could not update that item.", "error");
      return;
    }
    cartState = data.cart;
    renderCart(data.cart);
    document.dispatchEvent(new CustomEvent("munchzy:cart-updated", { detail: data.cart }));
  }

  function initCartDrawer() {
    if (!drawer) return;
    $$("[data-cart-open]").forEach((trigger) => {
      trigger.addEventListener("click", (event) => {
        if (!M.isCustomer) return; // guests and owners follow the link
        event.preventDefault();
        openDrawer();
      });
    });
    $$("[data-cart-close]").forEach((trigger) => trigger.addEventListener("click", closeDrawer));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && drawer.classList.contains("is-open")) closeDrawer();
    });
    if (M.isCustomer) loadCart();
    document.addEventListener("munchzy:cart-updated", (event) => {
      if (event.detail) renderCart(event.detail);
    });
    document.addEventListener("munchzy:cart-toast", (event) => {
      if (event.detail) toast(event.detail, "success", 2600);
    });
  }

  M.refreshCart = loadCart;
  M.openCart = openDrawer;
  M.changeCartItem = changeItem;

  /* Auto-submitting filters and small form niceties ------------------------ */

  function initForms() {
    $$("[data-auto-submit]").forEach((control) => {
      control.addEventListener("change", () => {
        const form = control.closest("form");
        if (form) form.submit();
      });
    });

    const filterToggle = $("[data-filter-toggle]");
    const filterPanel = $("#filterPanel");
    if (filterToggle && filterPanel) {
      filterToggle.addEventListener("click", () => {
        const open = filterPanel.classList.toggle("is-open");
        filterToggle.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }

    $$("[data-card-number]").forEach((input) => {
      input.addEventListener("input", () => {
        const digits = input.value.replace(/\D/g, "").slice(0, 16);
        input.value = digits.replace(/(.{4})/g, "$1 ").trim();
      });
    });

    $$("[data-pay-form]").forEach((form) => {
      form.addEventListener("submit", () => {
        const button = $(".pay-btn", form);
        const spinner = $(".pay-spinner", form);
        const label = $(".pay-btn-label", form);
        if (button) button.disabled = true;
        if (spinner) spinner.hidden = false;
        if (label) label.textContent = "Talking to the demo bank…";
      });
    });
  }

  /* Tiny HTML helpers ------------------------------------------------------ */

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function escapeAttr(value) {
    return escapeHtml(value).replace(/`/g, "&#96;");
  }

  /* Boot ------------------------------------------------------------------- */

  function boot() {
    initTheme();
    initHeader();
    showFlashMessages();
    initSearch();
    initFavorites();
    initCartDrawer();
    initForms();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
