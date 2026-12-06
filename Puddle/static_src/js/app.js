(() => {
  const dismissToast = (toast) => {
    if (!toast) return;
    toast.style.opacity = "0";
    toast.style.transform = "translateY(-4px)";
    window.setTimeout(() => toast.remove(), 180);
  };

  document.querySelectorAll("[data-toast-close]").forEach((button) => {
    button.addEventListener("click", () => dismissToast(button.closest(".toast")));
  });

  document.querySelectorAll(".toast-success, .toast-info").forEach((toast) => {
    window.setTimeout(() => dismissToast(toast), 5000);
  });

  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    const input = document.getElementById(button.dataset.target);
    if (!input) return;
    button.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.textContent = show ? "Hide" : "Show";
      button.setAttribute("aria-pressed", String(show));
      button.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
  });

  // Menus close on outside click or Escape; panels marked data-persist (such
  // as the mobile Filters form) stay open while their fields are in use.
  document.addEventListener("click", (event) => {
    document.querySelectorAll("details[open]:not([data-persist])").forEach((details) => {
      if (!details.contains(event.target)) details.removeAttribute("open");
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    document.querySelectorAll("details[open]:not([data-persist])").forEach((details) => {
      details.removeAttribute("open");
    });
  });
})();
