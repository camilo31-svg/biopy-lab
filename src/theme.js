const colorTheme = (() => {
    const key = "biopylab.theme";
    const system = matchMedia("(prefers-color-scheme: dark)");
    let preference;
    try { preference = localStorage.getItem(key); } catch {}
    if (preference !== "dark" && preference !== "light") preference = null;

    function current() {
        return preference || (system.matches ? "dark" : "light");
    }

    function apply() {
        const theme = current();
        document.documentElement.dataset.theme = theme;
        document.querySelector('meta[name="theme-color"]').content = theme === "dark" ? "#1d1728" : "#f8f7fd";
        window.dispatchEvent(new Event("biopy-theme"));
    }

    system.addEventListener("change", () => { if (!preference) apply(); });
    apply();
    return {
        current,
        toggle() {
            preference = current() === "dark" ? "light" : "dark";
            try { localStorage.setItem(key, preference); } catch {}
            apply();
        },
    };
})();
