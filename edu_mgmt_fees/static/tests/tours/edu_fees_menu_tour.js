import { registry } from "@web/core/registry";
import { stepUtils } from "@web_tour/tour_utils";

function openMenu(section, item, view) {
    return [
        { content: `Open ${section}`, trigger: `.o_main_navbar .dropdown-toggle:contains(${section})`, run: "click" },
        { content: `Open ${item}`, trigger: `.dropdown-item:contains(${item})`, run: "click" },
        { content: `${item} is displayed`, trigger: `.o_breadcrumb:contains(${item}), ${view}` },
    ];
}

registry.category("web_tour.tours").add("edu_mgmt_fees_accounting_menus", {
    url: "/odoo",
    steps: () => [
        ...stepUtils.goToAppSteps("accountant.menu_accounting", "Open the Accounting app"),
        ...openMenu("Education Fees", "Generate Challans", ".o_list_view"),
        ...openMenu("Education Fees", "Fee Challans", ".o_list_view"),
        ...openMenu("Education Fees", "Fee Defaulters", ".o_list_view"),
        ...openMenu("Education Fees", "Student Concessions", ".o_list_view"),
        ...openMenu("Configuration", "Fee Structures", ".o_list_view"),
        ...openMenu("Configuration", "Fee Heads", ".o_list_view"),
        {
            content: "Fee heads list has rows",
            trigger: ".o_list_view .o_data_row",
        },
    ],
});
