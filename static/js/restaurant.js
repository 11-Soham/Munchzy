/* Munchzy · restaurant page
   Portion choice, add-to-cart steppers, cart conflicts, menu search + veg filter. */

(function () {
  "use strict";

  const M = (window.MUNCHZY = window.MUNCHZY || {});
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const fallbackImage = M.staticFallback || "/static/images/fallback-food.svg";

  function inr(value) {
    return "₹" + Math.round(Number(value) || 0).toLocaleString("en-IN");
  }

  function csrf() {
    return (
      M.csrfToken ||
      ($('meta[name="csrf-token"]') && $('meta[name="csrf-token"]').content) ||
      ""
    );
  }

  async function post(url, payload) {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        "X-CSRF-Token": csrf(),
      },
      body: JSON.stringify(payload),
    });
    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = { ok: false, error: "Something went wrong. Please try again." };
    }
    return { response, data };
  }

  const actions = $$("[data-dish-action]");
  if (!actions.length) return;

  /* Local mirror of the cart, keyed by dish_id:portion --------------------- */

  const cart = new Map(); // key -> { id, quantity }

  function keyFor(dishId, portion) {
    return String(dishId) + ":" + portion;
  }

  function readInitialCart() {
    const script = $("#initialCartData");
    if (!script) return;
    try {
      const items = JSON.parse(script.textContent || "[]");
      items.forEach((item) => {
        cart.set(keyFor(item.dish_id, item.portion), {
          id: item.id,
          quantity: item.quantity,
        });
      });
    } catch (error) {
      /* no cart yet */
    }
  }

  function absorbCart(state) {
    cart.clear();
    if (!state) return renderAll();
    const items = state.items || [];
    items.forEach((item) => {
      cart.set(keyFor(item.dish_id, item.portion), {
        id: item.cart_item_id,
        quantity: item.quantity,
      });
    });
    renderAll();
  }

  function currentPortion(action) {
    return action.getAttribute("data-portion") || "Full";
  }

  function priceFor(action) {
    const portion = currentPortion(action);
    const raw =
      portion === "Half"
        ? action.getAttribute("data-price-half")
        : action.getAttribute("data-price-full");
    return raw ? Number(raw) : 0;
  }

  function syncAction(action) {
    const dishId = action.getAttribute("data-dish-id");
    const portion = currentPortion(action);
    const entry = cart.get(keyFor(dishId, portion));
    const priceNode = $("[data-current-price]", action);
    const addBtn = $("[data-add-to-cart]", action);
    const stepper = $("[data-stepper]", action);
    const qtyNode = $("[data-step-qty]", action);

    if (priceNode) priceNode.textContent = inr(priceFor(action));

    const quantity = entry ? entry.quantity : 0;
    if (stepper) {
      stepper.hidden = quantity === 0;
      if (qtyNode) qtyNode.textContent = quantity;
    }
    if (addBtn) addBtn.hidden = quantity > 0;
  }

  function renderAll() {
    actions.forEach(syncAction);
  }

  /* Cart actions ----------------------------------------------------------- */

  let pendingConflict = null;
  const modal = $("#replaceCartModal");

  function showConflict(detail) {
    if (!modal) return;
    pendingConflict = detail;
    const message = $("[data-replace-message]", modal);
    if (message) {
      message.textContent = `Your cart has ${detail.current_restaurant || "another restaurant"}. Replace it with ${detail.new_restaurant || "this restaurant"}?`;
    }
    modal.hidden = false;
  }

  function hideConflict() {
    if (modal) modal.hidden = true;
    pendingConflict = null;
  }

  async function addDish(action, quantity, replace) {
    const payload = {
      dish_id: Number(action.getAttribute("data-dish-id")),
      portion: currentPortion(action),
      quantity: quantity || 1,
      replace: replace ? "1" : "",
    };

    const { response, data } = await post("/api/cart/add", payload);

    if (response.status === 401) {
      window.location.href = M.loginUrl || "/auth/login";
      return;
    }
    if (response.status === 403) {
      M.toast((data && data.error) || "Restaurant accounts can't order.", "error");
      return;
    }
    if (response.status === 409 && data && data.conflict) {
      showConflict(data);
      return;
    }
    if (!response.ok || !data.ok) {
      M.toast((data && data.error) || "Could not add that dish.", "error");
      return;
    }

    absorbCart(data.cart);
    document.dispatchEvent(new CustomEvent("munchzy:cart-updated", { detail: data.cart }));
    const added = (data.cart.items || []).find(
      (item) =>
        item.dish_id === payload.dish_id && item.portion === payload.portion
    );
    M.toast(added ? `${added.name} added to your cart. 🛒` : "Added to your cart. 🛒", "success", 2200);
  }

  async function changeQuantity(action, delta) {
    const dishId = action.getAttribute("data-dish-id");
    const portion = currentPortion(action);
    const entry = cart.get(keyFor(dishId, portion));
    if (!entry) return;

    const next = entry.quantity + delta;
    const { response, data } = await post("/api/cart/update", {
      item_id: entry.id,
      quantity: Math.max(next, 0),
    });

    if (response.status === 401) {
      window.location.href = M.loginUrl || "/auth/login";
      return;
    }
    if (!response.ok || !data.ok) {
      M.toast((data && data.error) || "Could not update your cart.", "error");
      return;
    }
    absorbCart(data.cart);
    document.dispatchEvent(new CustomEvent("munchzy:cart-updated", { detail: data.cart }));
    if (next <= 0) M.toast("Item removed from your cart.", "info", 1800);
  }

  actions.forEach((action) => {
    const addBtn = $("[data-add-to-cart]", action);
    const up = $("[data-step-up]", action);
    const down = $("[data-step-down]", action);
    const radios = $$("[data-portion-radio]", action);

    if (addBtn) {
      addBtn.addEventListener("click", () => {
        if (!M.loggedIn) {
          window.location.href = M.loginUrl || "/auth/login";
          return;
        }
        addDish(action, 1, false);
      });
    }

    if (up) up.addEventListener("click", () => changeQuantity(action, 1));
    if (down) down.addEventListener("click", () => changeQuantity(action, -1));

    radios.forEach((radio) => {
      radio.addEventListener("change", () => {
        if (!radio.checked) return;
        action.setAttribute("data-portion", radio.value);
        syncAction(action);
      });
    });
  });

  if (modal) {
    const confirm = $("[data-replace-confirm]", modal);
    const cancel = $("[data-replace-cancel]", modal);
    if (cancel) cancel.addEventListener("click", hideConflict);
    if (confirm) {
      confirm.addEventListener("click", async () => {
        if (!pendingConflict) return;
        const detail = pendingConflict;
        hideConflict();
        const action = actions.find(
          (node) => node.getAttribute("data-dish-id") === String(detail.dish_id)
        );
        if (action) {
          if (detail.portion) action.setAttribute("data-portion", detail.portion);
          action.querySelectorAll("[data-portion-radio]").forEach((radio) => {
            radio.checked = radio.value === (detail.portion || "Full");
          });
          await addDish(action, detail.quantity || 1, true);
        }
      });
    }
    modal.addEventListener("click", (event) => {
      if (event.target === modal) hideConflict();
    });
  }

  /* Keep in sync when the cart drawer changes something -------------------- */

  document.addEventListener("munchzy:cart-updated", (event) => {
    if (event.detail) absorbCart(event.detail);
  });

  /* Menu search + veg filter ---------------------------------------------- */

  const menuSearch = $("[data-menu-search]");
  const vegToggle = $("[data-veg-toggle]");
  const empty = $("[data-menu-empty]");
  const sections = $$("[data-menu-section]");

  function applyMenuFilters() {
    const term = (menuSearch ? menuSearch.value : "").trim().toLowerCase();
    const vegOnly = vegToggle ? vegToggle.checked : false;
    let visibleTotal = 0;

    sections.forEach((section) => {
      let sectionVisible = 0;
      $$("[data-dish-card]", section).forEach((card) => {
        const text = card.textContent.toLowerCase();
        const isVeg = card.getAttribute("data-is-veg") === "1";
        const visible = (!term || text.includes(term)) && (!vegOnly || isVeg);
        card.classList.toggle("is-hidden", !visible);
        if (visible) {
          sectionVisible += 1;
          visibleTotal += 1;
        }
      });
      section.classList.toggle("is-hidden", sectionVisible === 0);
    });

    if (empty) empty.hidden = visibleTotal !== 0;
  }

  if (menuSearch) {
    menuSearch.addEventListener("input", applyMenuFilters);
  }
  if (vegToggle) {
    vegToggle.addEventListener("change", applyMenuFilters);
  }

  $$(".menu-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      $$(".menu-tab").forEach((other) => other.classList.remove("is-active"));
      tab.classList.add("is-active");
    });
  });

  readInitialCart();
  renderAll();
})();
