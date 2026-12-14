# Education Management – Education ERP + LMS for Odoo 18 / 19 / 20

School, college and university management for **Odoo 18, 19 and 20, Community and Enterprise**, built around
Pakistani institutions. Every module is standalone and only extends Odoo through inheritance.

| Module | Status | Depends on |
|---|---|---|
| `edu_mgmt_core` – campuses, years/terms, programs, classes/semesters, subjects, sections, students, guardians, teachers, enrollments, promotion, SLC, ID cards | done | `hr` |
| `edu_mgmt_admission` – campaigns, quotas, merit formula, entry test, merit lists, one-click admission | done | `edu_mgmt_core` |
| `edu_mgmt_fees` – fee heads/structures, concessions, challan batches, 3-part bank challan, late fine, 236I tax, defaulters (menu in Invoicing on Community) | done | `edu_mgmt_core`, `account` |
| `edu_mgmt_fees_accountant` – auto-install bridge (Enterprise): moves Education Fees into the Accounting app | done | `edu_mgmt_fees`, `accountant` |
| `edu_mgmt_timetable` – bell schedule, section timetables, teacher/room clash detection, arrangements, teaching load | done | `edu_mgmt_core` |
| `edu_mgmt_attendance` – daily/subject attendance, leave applications, short attendance, absent e-mails, monthly register | done | `edu_mgmt_core` |
| `edu_mgmt_exam` – grading (BISE/HEC/Cambridge), date sheet, marks entry, results, positions, GPA/CGPA, DMC, tabulation, transcript | done | `edu_mgmt_core` |
| `edu_mgmt_lms` – eLearning courses linked to sections (auto enroll), assignments & portal submissions, live classes, student/parent portal, completion certificates | done | `edu_mgmt_core`, `website_slides` |
| `edu_mgmt_library` – catalogue, accession register, issue/return/renew, late fines | done | `edu_mgmt_core` |
| `edu_mgmt_transport` – vehicles, routes & stops, student allocation, route sheet | done | `edu_mgmt_core` |
| `edu_mgmt_hostel` – hostels, rooms, beds, allocation with gender/capacity checks, mess | done | `edu_mgmt_core` |
| `edu_mgmt_admission_website` – online admission form, application status, admit card download | done | `edu_mgmt_admission`, `website` |
| `edu_mgmt_notify` – SMS/WhatsApp gateways (generic HTTP, Twilio, WhatsApp Cloud), queue, bulk messages | done | `edu_mgmt_core` |
| `edu_mgmt_transport_fees`, `edu_mgmt_hostel_fees`, `edu_mgmt_notify_attendance`, `edu_mgmt_notify_fees` – auto-install bridges | done | |
| `edu_mgmt_dashboard` – home-page dashboards (KPIs, charts, tables per area, campus / year filters) | done | `edu_mgmt_core` |
| `edu_mgmt_suite` – installs everything in one click | done | all of the above |

## Branches, compatibility and upgrades

| Branch | Odoo version |
|---|---|
| `18.0` | Odoo 18 Community / Enterprise |
| `19.0` (= `main`) | Odoo 19 Community / Enterprise |
| `20.0` | Odoo 20 Community / Enterprise |

Odoo changes its framework every major version (Odoo 20 replaced `ir.model.access` + `ir.rule` by `ir.access`,
portal home cards became `portal.entry` records, ...), so like every Odoo app there is one branch per version,
with the same features and the same technical names (modules, models, fields, XML ids).

* Manifest versions are series-neutral (`'version': '1.0.0'`); Odoo shows them as `18.0.1.0.0` / `19.0.1.0.0` /
  `20.0.1.0.0` depending on which branch is installed.
* Only Community modules are required; Enterprise-only behaviour lives in auto-install bridges.
* No core files are changed. To move a database to a newer major version (18 → 19, 19 → 20, or later 20 → 21):
  migrate the core with Odoo's upgrade service (upgrade.odoo.com), switch the addons path to this repo's branch
  for the new version, then run `-u all`. Because XML ids and model names never change between branches, data
  stays intact.
* For a schema change in a future release bump the version (e.g. `1.1.0`) and add `<module>/migrations/1.1.0/` scripts.

## Install on a new server

1. Copy (or `git clone`) this repository and add its `Odoo_dd_education_management/` folder to `addons_path`
   (that's the folder that actually contains the 19 installable modules).
2. Restart Odoo, *Apps → Update Apps List*, install **Education Management Suite** (or single modules).
3. Set the company country/currency first so the right chart of accounts is loaded for Fees.
   Python dependency: `requests` (already part of Odoo).

## Run the development instance

```bash
python odoo-bin -c server/odoo.conf -d edu_mgmt --db-filter ^edu_mgmt$ \
  --addons-path "<odoo>/addons,D:\Odoo_Education" --http-port 8071 --gevent-port 8073
```

## Tests

```bash
python odoo-bin ... -i edu_mgmt_suite -u <all edu_mgmt_* modules> \
  --test-tags edu_mgmt --stop-after-init
```

## Marketplace

Every module has `static/description/icon.png`, `banner.png` and `index.html` (store page) and an `images` key in
its manifest. Author, website and support e-mail are set (DeliveryDevs); a top-level `LICENSE` file with the full
OPL-1 text is included. Still open before publishing: set a real `price`/`currency` (currently unset, i.e. free),
add real product screenshots, and run the test suite on clean Odoo 18, 19 and 20 Community and Enterprise
databases. Licence: OPL-1 (Odoo Proprietary License). Only Community modules are required (hr, account, website,
website_slides, portal), so it runs on both editions.
