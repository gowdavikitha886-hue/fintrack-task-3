/* =========================================================================
   FinTrack — Front-end interactions
   Only UI behaviour and chart rendering live here.
   All expense calculations, filtering and CSV work happen in Python.
   ========================================================================= */

/* ---------- Theme (light / dark) ---------- */
function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("fintrack-theme", theme);
    refreshChartThemes();
}

function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    applyTheme(current === "dark" ? "light" : "dark");
    showToast("Switched to " + (current === "dark" ? "light" : "dark") + " mode", "info");
}

// Apply the saved theme as early as possible.
(function () {
    const saved = localStorage.getItem("fintrack-theme");
    if (saved) document.documentElement.setAttribute("data-theme", saved);
})();

/* ---------- Responsive sidebar ---------- */
function toggleSidebar() {
    document.getElementById("sidebar").classList.toggle("open");
    document.getElementById("sidebarOverlay").classList.toggle("show");
}

/* ---------- Common Chart.js helpers ---------- */
function themeColors() {
    const cs = getComputedStyle(document.documentElement);
    return {
        text: cs.getPropertyValue("--text-muted").trim() || "#94a3b8",
        grid: cs.getPropertyValue("--border").trim() || "rgba(148,163,184,0.13)"
    };
}

function legendLabelConfig() {
    return {
        color: themeColors().text,
        boxWidth: 12,
        boxHeight: 12,
        padding: 14,
        font: { family: "Inter", size: 11 }
    };
}

function chartOptions(prefix) {
    const c = themeColors();
    return {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { intersect: false, mode: "index" },
        plugins: {
            legend: { display: true, position: "top", labels: legendLabelConfig() },
            tooltip: {
                backgroundColor: "rgba(15,20,40,0.95)",
                padding: 12,
                cornerRadius: 10,
                callbacks: {
                    label: ctx => " " + ctx.dataset.label + ": " + prefix +
                        Number(ctx.raw).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
                }
            }
        },
        scales: {
            x: {
                ticks: { color: c.text, font: { size: 11 } },
                grid: { color: c.grid, drawBorder: false },
                border: { display: false }
            },
            y: {
                beginAtZero: true,
                ticks: {
                    color: c.text,
                    font: { size: 11 },
                    callback: v => prefix + Number(v).toLocaleString("en-IN")
                },
                grid: { color: c.grid, drawBorder: false },
                border: { display: false }
            }
        }
    };
}

// Keep references to every chart so theme switches can restyle them live.
window.fintrackCharts = [];
function registerChart(chart) {
    window.fintrackCharts.push(chart);
    return chart;
}
function refreshChartThemes() {
    (window.fintrackCharts || []).forEach(chart => {
        if (chart.options.scales && chart.options.scales.x) {
            const c = themeColors();
            chart.options.scales.x.ticks.color = c.text;
            chart.options.scales.x.grid.color = c.grid;
            if (chart.options.scales.y) {
                chart.options.scales.y.ticks.color = c.text;
                chart.options.scales.y.grid.color = c.grid;
            }
        }
        if (chart.options.plugins && chart.options.plugins.legend) {
            chart.options.plugins.legend.labels = legendLabelConfig();
        }
        chart.update("none");
    });
}

/* ---------- Animated number counters ---------- */
function animateCounters() {
    document.querySelectorAll(".counter").forEach(el => {
        const target = parseFloat(el.dataset.target || "0");
        const isInt = el.classList.contains("counter-int");
        const duration = 1100;
        const start = performance.now();

        function step(now) {
            const progress = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
            const value = target * eased;
            el.textContent = isInt
                ? Math.round(value).toLocaleString("en-IN")
                : "₹" + value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            if (progress < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    });
}

/* ---------- Toast notifications ---------- */
function showToast(message, category) {
    const stack = document.getElementById("toastStack");
    if (!stack) return;
    const toast = document.createElement("div");
    toast.className = "toast toast-" + (category || "info");
    toast.innerHTML =
        '<div class="toast-icon"><i data-lucide="' +
        (category === "success" ? "check-circle-2" : category === "error" ? "circle-alert" : "info") +
        '"></i></div><span></span><button aria-label="Dismiss"><i data-lucide="x"></i></button>';
    toast.querySelector("span").textContent = message;
    toast.querySelector("button").onclick = () => toast.remove();
    stack.appendChild(toast);
    if (window.lucide) lucide.createIcons({ nodes: [toast] });
    setTimeout(() => {
        toast.style.opacity = "0";
        toast.style.transform = "translateX(30px)";
        toast.style.transition = "all .3s ease";
        setTimeout(() => toast.remove(), 300);
    }, 4200);
}

/* ---------- Copy expense details (JSON endpoint) ---------- */
async function copyExpense(id) {
    try {
        const response = await fetch("/api/expenses/" + encodeURIComponent(id));
        if (!response.ok) throw new Error("Not found");
        const e = await response.json();
        const text =
            e.expense_id + " | " + e.title + "\n" +
            "Amount: ₹" + e.amount + "\n" +
            "Category: " + e.category + "\n" +
            "Date: " + e.date + "\n" +
            "Payment: " + e.payment_method + "\n" +
            "Description: " + (e.description || "—");
        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(text);
        } else {
            // Fallback for non-secure contexts (e.g. accessing via a LAN IP).
            const helper = document.createElement("textarea");
            helper.value = text;
            helper.style.position = "fixed";
            helper.style.opacity = "0";
            document.body.appendChild(helper);
            helper.select();
            document.execCommand("copy");
            helper.remove();
        }
        showToast("Details copied to clipboard", "success");
    } catch (err) {
        showToast("Could not copy expense details", "error");
    }
}

/* ---------- Budget modal ---------- */
function openBudgetModal() { document.getElementById("budgetModal").classList.add("show"); }
function closeBudgetModal(event) {
    if (!event || event.target.id === "budgetModal") {
        document.getElementById("budgetModal").classList.remove("show");
    }
}

/* ---------- Form field error helpers ---------- */
function showFieldError(id, message) {
    const el = document.getElementById(id + "-error");
    if (el) el.textContent = message;
    const input = document.getElementById(id);
    if (input) input.style.borderColor = "#ef4444";
}
function clearFieldErrors() {
    document.querySelectorAll(".field-error").forEach(el => { el.textContent = ""; });
    document.querySelectorAll(".field-input").forEach(el => { el.style.borderColor = ""; });
}

/* ---------- Boot: icons, toasts, keyboard shortcuts ---------- */
document.addEventListener("DOMContentLoaded", function () {
    if (window.lucide) lucide.createIcons();

    // Auto-dismiss flashed toasts after a short delay.
    document.querySelectorAll("[data-toast]").forEach(toast => {
        setTimeout(() => {
            if (!toast.isConnected) return;
            toast.style.opacity = "0";
            toast.style.transform = "translateX(30px)";
            toast.style.transition = "all .3s ease";
            setTimeout(() => toast.remove(), 300);
        }, 4500);
    });

    // Escape closes any open modal / sidebar.
    document.addEventListener("keydown", function (e) {
        if (e.key === "Escape") {
            document.querySelectorAll(".modal-backdrop.show").forEach(m => m.classList.remove("show"));
            document.getElementById("sidebar")?.classList.remove("open");
            document.getElementById("sidebarOverlay")?.classList.remove("show");
        }
    });
});
