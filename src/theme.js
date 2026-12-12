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

const textSize = (() => {
    const key = "biopylab.text-size";
    const options = [
        [90, "Compacta"],
        [100, "Normal"],
        [115, "Mediana"],
        [130, "Grande"],
        [150, "Muy grande"],
    ];
    const valid = value => options.some(([scale]) => scale === value);
    let selected = 100;
    try {
        const saved = Number(localStorage.getItem(key));
        if (valid(saved)) selected = saved;
    } catch {}

    function apply() {
        document.documentElement.style.setProperty("--font-scale", String(selected / 100));
        document.documentElement.dataset.textSize = String(selected);
    }

    apply();
    return {
        options,
        current: () => selected,
        set(value) {
            if (!valid(value)) return;
            selected = value;
            apply();
            try { localStorage.setItem(key, String(selected)); } catch {}
        },
    };
})();
