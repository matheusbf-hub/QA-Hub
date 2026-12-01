(() => {
    const shell = document.querySelector("[data-app-shell]");
    const toggle = document.querySelector("[data-sidebar-toggle]");
    const panel = document.querySelector("[data-sidebar-panel]");

    if (!shell || !toggle || !panel) {
        return;
    }

    const closeButton = shell.querySelector("[data-sidebar-close]");

    const setMenuOpen = (isOpen) => {
        shell.classList.toggle("sidebar-open", isOpen);
        toggle.setAttribute("aria-expanded", String(isOpen));
        toggle.setAttribute("aria-label", isOpen ? "Fechar menu" : "Abrir menu");
    };

    toggle.addEventListener("click", () => {
        setMenuOpen(toggle.getAttribute("aria-expanded") !== "true");
    });

    if (closeButton) {
        closeButton.addEventListener("click", () => setMenuOpen(false));
    }

    panel.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => setMenuOpen(false));
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && shell.classList.contains("sidebar-open")) {
            setMenuOpen(false);
            toggle.focus();
        }
    });
})();