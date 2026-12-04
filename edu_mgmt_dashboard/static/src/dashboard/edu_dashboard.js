import { Component, onMounted, onPatched, onWillStart, onWillUnmount, proxy, signal, status, useProps } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { formatFloat, formatMonetary } from "@web/views/fields/formatters";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const PALETTE = ["#2f6fb3", "#ffb000", "#17a2b8", "#e4572e", "#28a745", "#8f5ad6",
                 "#f28f3b", "#20c997", "#d63384", "#6c757d", "#4b8bbe", "#ff6f59"];
const PERIODS = [
    ["today", _t("Today")], ["week", _t("This Week")], ["month", _t("This Month")],
    ["last_month", _t("Last Month")], ["quarter", _t("Quarter")], ["session", _t("Session")],
    ["custom", _t("Custom")],
];
// meaning-based colours for status charts (green = good, red = bad, amber = attention)
const SEMANTIC = [
    [/^(present|paid|pass|admitted|sent|available|selected|graded|returned|occupied|collected|attended|submitted)$/i, "#28a745"],
    [/^(absent|overdue|fail|failed|rejected|lost|not submitted|missing|unpaid|missed)$/i, "#e4572e"],
    [/^(late|partially paid|supplementary|waiting|waitlisted|queued|pending|issued|half day|to do|damaged)$/i, "#ffb000"],
    [/^(leave|verified|submitted online|free|not due|not passed)$/i, "#17a2b8"],
];
const SWITCHABLE = ["bar", "hbar", "line", "doughnut", "pie"];
const REFRESH_MS = 120000;

export class EduMgmtDashboard extends Component {
    static template = "edu_mgmt_dashboard.Dashboard";
    props = useProps({ ...standardActionServiceProps });
    root = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.charts = {};
        this.periods = PERIODS;
        this.switchable = SWITCHABLE;
        this.state = proxy({
            data: null, loading: true, campusId: false, yearId: false, period: "month",
            dateFrom: "", dateTo: "", collapsed: {}, expanded: null, chartTypes: {}, sort: {},
            autoRefresh: false,
        });
        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            await this.load();
        });
        onMounted(() => this.renderCharts());
        onPatched(() => this.renderCharts());
        onWillUnmount(() => {
            this.destroyCharts();
            clearInterval(this.timer);
        });
    }

    // ------------------------------------------------------------------
    // data
    // ------------------------------------------------------------------
    async load() {
        // Odoo 20 (Owl 3): service calls on a destroyed component throw instead of hanging
        if (status(this) === "destroyed") {
            return;
        }
        this.state.loading = true;
        try {
            const data = await this.orm.call("edu.mgmt.dashboard", "get_dashboard_data", [], {
                campus_id: this.state.campusId || false,
                academic_year_id: this.state.yearId || false,
                period: this.state.period,
                date_from: this.state.period === "custom" ? this.state.dateFrom || false : false,
                date_to: this.state.period === "custom" ? this.state.dateTo || false : false,
            });
            this.state.campusId = data.filters.campus_id;
            this.state.yearId = data.filters.academic_year_id;
            if (!this.state.dateFrom) {
                this.state.dateFrom = data.filters.date_from;
                this.state.dateTo = data.filters.date_to;
            }
            this.state.data = data;
        } finally {
            this.state.loading = false;
        }
    }

    async onFilterChange(ev, key) {
        this.state[key] = parseInt(ev.target.value) || false;
        await this.load();
    }

    async setPeriod(period) {
        this.state.period = period;
        if (period !== "custom") {
            this.state.dateFrom = "";
            this.state.dateTo = "";
            await this.load();
        }
    }

    async applyCustom() {
        if (this.state.dateFrom && this.state.dateTo) {
            await this.load();
        }
    }

    toggleAutoRefresh() {
        this.state.autoRefresh = !this.state.autoRefresh;
        clearInterval(this.timer);
        if (this.state.autoRefresh) {
            this.timer = setInterval(() => this.load(), REFRESH_MS);
            this.notification.add(_t("Dashboard refreshes every 2 minutes"), { type: "info" });
        }
    }

    print() {
        window.print();
    }

    // ------------------------------------------------------------------
    // navigation
    // ------------------------------------------------------------------
    scrollTo(key) {
        this.state.collapsed[key] = false;
        const el = this.root()?.querySelector(`#edu_section_${key}`);
        el?.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    toggleSection(key) {
        this.state.collapsed[key] = !this.state.collapsed[key];
    }

    open(action) {
        if (!action) {
            return;
        }
        const views = action.res_id ? [[false, "form"]] : action.views.map((v) => [false, v]);
        this.action.doAction({
            type: "ir.actions.act_window",
            name: action.name,
            res_model: action.res_model,
            res_id: action.res_id || undefined,
            domain: action.res_id ? [] : action.domain,
            context: action.context || {},
            views,
            target: "current",
        });
    }

    // ------------------------------------------------------------------
    // formatting
    // ------------------------------------------------------------------
    format(value, fmt) {
        if (value === null || value === undefined || value === false) {
            return "-";
        }
        if (typeof value === "string") {
            return value;
        }
        if (fmt === "money") {
            return formatMonetary(value, { currencyId: this.state.data.currency_id, digits: [16, 0] });
        }
        if (fmt === "pct" || fmt === "bar") {
            return `${formatFloat(value, { digits: [16, 1] })}%`;
        }
        if (fmt === "float") {
            return formatFloat(value, { digits: [16, 1] });
        }
        return formatFloat(value, { digits: [16, 0] });
    }

    deltaClass(k) {
        if (k.delta === null || k.delta === undefined || k.delta === 0) {
            return "text-muted";
        }
        const up = k.delta > 0;
        return (up && k.good === "up") || (!up && k.good === "down") ? "text-success" : "text-danger";
    }

    deltaIcon(k) {
        return k.delta > 0 ? "fa-caret-up" : k.delta < 0 ? "fa-caret-down" : "fa-minus";
    }

    targetReached(k) {
        return k.target && k.value >= k.target;
    }

    heatStyle(value, lowIsBad) {
        if (value === null || value === undefined) {
            return "";
        }
        const v = Math.max(0, Math.min(100, value));
        const score = lowIsBad ? v : 100 - v;
        // red (0) -> amber (50) -> green (100)
        const hue = Math.round((score / 100) * 120);
        return `background-color: hsla(${hue}, 70%, 45%, 0.85); color: #fff;`;
    }

    sizeClass(size) {
        return { 4: "col-12 col-md-6 col-xl-4", 6: "col-12 col-xl-6", 8: "col-12 col-xl-8", 12: "col-12" }[size]
            || "col-12 col-md-6 col-xl-4";
    }

    // ------------------------------------------------------------------
    // tables
    // ------------------------------------------------------------------
    sortedRows(tb) {
        const sort = this.state.sort[tb.id];
        const rows = tb.rows.map((row, index) => ({ row, index }));
        if (sort) {
            rows.sort((a, b) => {
                const x = a.row[sort.col];
                const y = b.row[sort.col];
                const cmp = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
                return sort.asc ? cmp : -cmp;
            });
        }
        return rows;
    }

    sortBy(tb, col) {
        const current = this.state.sort[tb.id];
        this.state.sort[tb.id] = { col, asc: current && current.col === col ? !current.asc : false };
    }

    exportCsv(tb) {
        const escape = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
        const lines = [tb.columns.map(escape).join(",")].concat(tb.rows.map((r) => r.map(escape).join(",")));
        this.download(new Blob(["﻿" + lines.join("\n")], { type: "text/csv" }), `${tb.title}.csv`);
    }

    download(blob, filename) {
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = filename;
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    }

    // ------------------------------------------------------------------
    // charts
    // ------------------------------------------------------------------
    chartType(spec) {
        return this.state.chartTypes[spec.id] || spec.type;
    }

    typeIcon(type) {
        return { bar: "fa-bar-chart", hbar: "fa-align-left", line: "fa-line-chart", doughnut: "fa-circle-o-notch",
                 pie: "fa-pie-chart" }[type];
    }

    setChartType(spec, type) {
        this.state.chartTypes[spec.id] = type;
    }

    downloadChart(spec) {
        const chart = this.charts[spec.id];
        if (chart) {
            const link = document.createElement("a");
            link.href = chart.toBase64Image();
            link.download = `${spec.title}.png`;
            link.click();
        }
    }

    toggleExpand(spec) {
        this.state.expanded = this.state.expanded === spec.id ? null : spec.id;
    }

    destroyCharts() {
        for (const chart of Object.values(this.charts)) {
            chart.destroy();
        }
        this.charts = {};
    }

    themeColors() {
        const style = getComputedStyle(this.root() || document.body);
        const text = style.color || "#444";
        const dark = document.documentElement.classList.contains("o_dark")
            || this.isDark(style.backgroundColor) || this.isDark(getComputedStyle(document.body).backgroundColor);
        return { text, grid: dark ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.06)", dark };
    }

    isDark(color) {
        const m = (color || "").match(/\d+/g);
        if (!m || m.length < 3) {
            return false;
        }
        return (0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]) < 128;
    }

    renderCharts() {
        if (!this.state.data || !this.root() || !window.Chart) {
            return;
        }
        this.destroyCharts();
        const theme = this.themeColors();
        window.Chart.defaults.color = theme.text;
        window.Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
        for (const section of this.state.data.sections) {
            if (this.state.collapsed[section.key]) {
                continue;
            }
            for (const spec of section.charts) {
                const canvas = this.root().querySelector(`canvas[data-chart="${spec.id}"]`);
                if (canvas && spec.labels.length) {
                    this.charts[spec.id] = new window.Chart(canvas, this.chartConfig(spec, theme));
                }
            }
            for (const k of section.kpis) {
                const canvas = this.root().querySelector(`canvas[data-spark="${section.key}-${k.label}"]`);
                if (canvas && k.spark && k.spark.length > 1) {
                    this.charts[`spark-${section.key}-${k.label}`] = new window.Chart(canvas, this.sparkConfig(k));
                }
            }
        }
    }

    sparkConfig(k) {
        return {
            type: "line",
            data: { labels: k.spark.map((_v, i) => i), datasets: [{ data: k.spark, borderColor: "#2f6fb3",
                backgroundColor: "rgba(47,111,179,0.15)", fill: true, tension: 0.35, pointRadius: 0, borderWidth: 2,
                spanGaps: true }] },
            options: { responsive: true, maintainAspectRatio: false, animation: false,
                plugins: { legend: { display: false }, tooltip: { enabled: false } },
                scales: { x: { display: false }, y: { display: false } } },
        };
    }

    chartConfig(spec, theme) {
        const type = this.chartType(spec);
        const fmt = (v) => this.format(v, spec.fmt);
        if (type === "gauge") {
            return this.gaugeConfig(spec, theme);
        }
        const round = ["doughnut", "pie"].includes(type);
        const horizontal = type === "hbar";
        const jsType = horizontal ? "bar" : type;
        const datasets = spec.datasets.map((ds, i) => {
            const color = PALETTE[i % PALETTE.length];
            if (round) {
                const colors = spec.labels.map((label, j) => {
                    const match = SEMANTIC.find(([re]) => re.test(String(label).trim()));
                    return match ? match[1] : PALETTE[j % PALETTE.length];
                });
                return { ...ds, backgroundColor: colors,
                         borderColor: theme.dark ? "#262a36" : "#fff", borderWidth: 2 };
            }
            if (jsType === "line") {
                return { ...ds, borderColor: color, backgroundColor: color + "26", fill: spec.datasets.length === 1,
                         tension: 0.35, spanGaps: true, pointRadius: 3, pointHoverRadius: 6, borderWidth: 2.5 };
            }
            return { ...ds, backgroundColor: color + "d9", hoverBackgroundColor: color, borderRadius: 5,
                     maxBarThickness: 42 };
        });
        const valueAxis = { beginAtZero: true, stacked: spec.stacked, grid: { color: theme.grid },
                            ticks: { callback: (v) => fmt(v), color: theme.text } };
        const catAxis = { stacked: spec.stacked, grid: { display: false },
                          ticks: { color: theme.text, autoSkip: true, maxRotation: 40 } };
        if (spec.fmt === "pct") {
            valueAxis.suggestedMax = 100;
        }
        if (!spec.fmt || spec.fmt === "int") {
            valueAxis.ticks.precision = 0; // counts: whole-number ticks only
        }
        return {
            type: jsType,
            data: { labels: spec.labels, datasets },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: horizontal ? "y" : "x",
                cutout: type === "doughnut" ? "62%" : undefined,
                interaction: { mode: round ? "nearest" : "index", intersect: round },
                plugins: {
                    legend: { display: round || datasets.length > 1, position: round ? "right" : "top",
                              labels: { color: theme.text, boxWidth: 12, usePointStyle: true } },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => {
                                const value = round ? ctx.parsed : (horizontal ? ctx.parsed.x : ctx.parsed.y);
                                let text = `${ctx.dataset.label || ctx.label}: ${fmt(value)}`;
                                if (round) {
                                    const total = ctx.dataset.data.reduce((a, b) => a + (b || 0), 0);
                                    text += total ? ` (${((value * 100) / total).toFixed(1)}%)` : "";
                                }
                                return text;
                            },
                        },
                    },
                },
                scales: round ? {} : horizontal ? { x: valueAxis, y: catAxis } : { y: valueAxis, x: catAxis },
                onHover: (ev, elements) => {
                    ev.native.target.style.cursor = elements.length && (spec.drills.length || spec.action) ? "pointer" : "default";
                },
                onClick: (_ev, elements) => {
                    if (elements.length && spec.drills[elements[0].index]) {
                        this.open(spec.drills[elements[0].index]);
                    } else if (spec.action) {
                        this.open(spec.action);
                    }
                },
            },
        };
    }

    gaugeConfig(spec, theme) {
        const value = spec.datasets[0].data[0] || 0;
        const color = value >= 85 ? "#28a745" : value >= 60 ? "#ffb000" : "#e4572e";
        const centerText = {
            id: "eduGaugeText",
            afterDraw: (chart) => {
                const { ctx, chartArea } = chart;
                ctx.save();
                ctx.fillStyle = theme.text;
                ctx.textAlign = "center";
                ctx.font = `700 ${Math.max(18, chartArea.width / 8)}px sans-serif`;
                ctx.fillText(this.format(value, "pct"), (chartArea.left + chartArea.right) / 2, chartArea.bottom - 8);
                ctx.restore();
            },
        };
        return {
            type: "doughnut",
            data: { labels: spec.labels, datasets: [{ data: [value, Math.max(0, 100 - value)],
                backgroundColor: [color, theme.dark ? "rgba(255,255,255,0.08)" : "#e9ecef"], borderWidth: 0 }] },
            options: { responsive: true, maintainAspectRatio: false, rotation: -90, circumference: 180, cutout: "72%",
                plugins: { legend: { display: false }, tooltip: { enabled: false } } },
            plugins: [centerText],
        };
    }

    get title() {
        return _t("Education Management Dashboard");
    }
}

registry.category("actions").add("edu_mgmt_dashboard", EduMgmtDashboard);
