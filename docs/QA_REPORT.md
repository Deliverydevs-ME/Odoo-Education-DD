# Education Management – Full-Cycle QA Report

**Date:** 2026-11-14  **Build:** 18 modules `edu_mgmt_*` (19.0.1.0.0)  **Platform:** Odoo 19.0e (Enterprise) +
Accounting, Sales, CRM installed  **Database:** `edu_mgmt` (Pakistan chart of accounts, PKR)

## Result

| Area | Result |
|---|---|
| Automated tests | **70 / 70 passed**, 0 skipped |
| Click-everywhere robot (real Chrome) – Administrator | passed (every menu, view, filter, group-by) |
| Click-everywhere robot – Officer / Registrar | passed |
| Click-everywhere robot – Teacher | passed |
| Browser tours | Dashboard tour, Accounting → Education Fees menu tour, portal & website forms – passed |
| End-to-end business cycle | passed (see below) |
| PDF reports | 17 rendered with real data; 2 wizard-only reports covered by their own module tests |
| Access-rights matrix | passed (teacher / officer / manager / portal / multi-company) |
| Server log during QA | 4 warnings, all intentional (blocked access attempts, simulated SMS timeout) |
| Live dashboard (light + dark mode) | 61 KPI cards, 39 charts, 0 error dialogs |

## Tests per module

| Module | Tests | Module | Tests |
|---|---|---|---|
| edu_mgmt_core | 9 | edu_mgmt_library | 4 |
| edu_mgmt_admission | 6 | edu_mgmt_transport | 3 |
| edu_mgmt_admission_website | 4 | edu_mgmt_transport_fees | 3 |
| edu_mgmt_fees | 12 | edu_mgmt_hostel | 3 |
| edu_mgmt_attendance | 7 | edu_mgmt_hostel_fees | 3 |
| edu_mgmt_timetable | 7 | edu_mgmt_notify | 8 |
| edu_mgmt_exam | 6 | edu_mgmt_notify_attendance | 3 |
| edu_mgmt_lms | 13 | edu_mgmt_notify_fees | 3 |
| edu_mgmt_dashboard | 6 | edu_mgmt_suite (QA) | 10 |

(Counts include setup/teardown entries reported by the Odoo test runner.)

## End-to-end cycle covered (`edu_mgmt_suite/tests/test_full_cycle_qa.py`)

Admission campaign → applications → document verification → quota merit list → admission (student, guardian,
enrollment) → transport and hostel allocation → fee challan (tuition + admission fee + transport + hostel rent +
mess) → payment in Accounting → attendance with absent SMS alert → exam, marks, publish, positions → LMS course
auto-enrolment and assignment → library issue / return → dashboard shows every area → leaving certificate removes
the student from online courses → promotion to the next class.

## Defects found during QA and fixed

| # | Defect | Fix |
|---|---|---|
| 1 | Dashboard: selecting a future / past session produced an empty date range; Admissions and Fees sections silently disappeared (IndexError) | Session period now covers the whole session when today is outside it; day lists can never be empty |
| 2 | Dashboard in dark mode: white text on light cards, invisible chart titles | Colours now come from Odoo SCSS theme variables, compiled separately for light and dark bundles |
| 3 | Fee "Due" counted paid challans as unpaid when Accounting leaves invoices "In Payment" | Outstanding amount treats "In Payment" as paid (fees, batches, challan print, arrears) |
| 4 | SMS queue marked every message "failed" when no gateway was configured | Queue now waits until a gateway is active (new test) |
| 5 | Fee tests failed on a database whose chart of accounts was not loaded | Tests load a chart automatically when no sales journal exists |
| 6 | Many2many table name exceeded PostgreSQL's 63-character limit after the technical rename | Explicit relation table name |
| 7 | Charts: integer axes showed duplicate ticks; status colours were not meaningful | Whole-number ticks; green/amber/red semantic colours |
| 8 | Live server kept serving old Python after module upgrade | Operational note: restart the Odoo service after every upgrade |

## Notes / limitations

* Fees (`edu_mgmt_fees`, transport/hostel/notify fee bridges and the Complete Suite) require **Odoo Enterprise
  Accounting**; all other modules run on Community and Enterprise.
* The demo SMS gateway is a placeholder and is archived; configure a real provider before enabling alerts.
* Browser tests need the Python package `websocket-client` and Google Chrome on the test machine.
* After every module upgrade on a running server, restart the Odoo process (Python code is loaded at start-up).
