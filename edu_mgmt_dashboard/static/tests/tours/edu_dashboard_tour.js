import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

registry.category("web_tour.tours").add("edu_mgmt_dashboard_tour", {
    url: "/odoo",
    steps: () => [
        ...stepUtils.goToAppSteps("edu_mgmt_core.menu_edu_mgmt_root", "Open the Education Management app"),
        {
            content: "The dashboard is the home page",
            trigger: ".o_edu_dashboard .o_edu_section_title:contains(Overview)",
        },
        {
            content: "KPI cards are rendered",
            trigger: ".o_edu_kpi .o_edu_kpi_value",
        },
        {
            content: "Charts are drawn",
            trigger: ".o_edu_chart_wrap canvas[data-chart='ov_gender']",
        },
        {
            content: "Open the active students list from the KPI card",
            trigger: ".o_edu_kpi.o_edu_clickable:contains(Active Students)",
            run: "click",
        },
        {
            content: "The student list opens",
            trigger: ".o_list_view, .o_kanban_view",
        },
    ],
});
