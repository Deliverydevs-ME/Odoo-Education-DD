# Publishing on the Odoo Apps Store

This repo ships 19 modules, but only 2 are Odoo "Applications" (`application: True` in the
manifest — the other 17 are regular add-on modules that extend one of these two and are not
submitted separately):

| Module | Role | Submit to the Store? |
|---|---|---|
| `edu_mgmt_core` | Base: campuses, students, teachers, enrollments | Optional — only if you want it listed standalone |
| `edu_mgmt_suite` | Flagship: installs all 13 feature modules in one click | **Yes — this is the app** |

Everything below is about **`edu_mgmt_suite`**, since that's what customers find and install from
the Apps store.

## 1. Store assets checklist

All under [`edu_mgmt_suite/static/description/`](edu_mgmt_suite/static/description/):

| File | Current | Used for | Status |
|---|---|---|---|
| `icon.png` | 256×256 | App icon in the Apps grid/list | ✅ present |
| `banner.gif` | 960×540 | Store page banner (declared in manifest `images`) | ✅ present |
| `thumbnail.png` | 512×512 | Search-result thumbnail | ✅ present |
| `index.html` | — | Full store listing page (rich HTML description) | ✅ present |
| `screenshots/*.jpeg` | 8 images | Embedded inside `index.html` | ✅ present |

Keep `icon.png` square (any size works, Odoo scales it — 256×256 is fine) and keep `banner.gif`
matching whatever `index.html` and the manifest reference, so the store preview and the in-app
Apps page stay in sync. To replace the logo/banner: drop the new files in with the same names
and I'll resize/wire them in.

## 2. Manifest checklist (`edu_mgmt_suite/__manifest__.py`)

Already satisfied on all 3 branches:

- `name`, `summary`, `description` — set
- `author`, `website`, `support` — set (`DeliveryDevs`, `https://deliverydevs.com`, `hello@deliverydevs.com`)
- `category` — `Education/Education Management`
- `license` — `OPL-1` (Odoo Proprietary License — this marks it as a **paid** app; Odoo's
  publishing flow will ask you to set a price and sign their reseller/publishing agreement)
- `images` — `['static/description/banner.gif']`
- `application: True`
- `version` — `18.0.1.0.0` / `19.0.1.0.0` / `20.0.1.0.0` per branch, matching the Odoo series as
  the Store requires

Nothing missing — the module is submission-ready as-is.

## 3. Submitting (per Odoo version)

The Store lists each Odoo series separately, so you submit once per branch:

1. Log in at [apps.odoo.com](https://apps.odoo.com) with an Odoo.com **Partner** account (required
   to publish paid apps — if DeliveryDevs doesn't have one yet, that's the blocker to resolve
   first).
2. From your Apps dashboard, **Submit a Module** (or **Publish**, wording has shifted between
   Odoo versions).
3. Point it at this repo — `https://github.com/Deliverydevs-ME/Odoo-Education-DD` — and the
   matching branch (`18.0`, `19.0`, or `20.0`). Odoo pulls the code directly; it doesn't need a
   zip upload.
4. Odoo runs its automated checks (manifest fields, icon/description present, no disallowed
   license mixing) and then a manual review. Fix anything it flags and re-submit — it re-pulls the
   same branch, so just push a new commit.
5. Repeat steps 2–4 for each of the other two branches once the first is approved, so all three
   Odoo versions are listed.

## 4. Keeping it live after the first publish

- Bump `version` in the manifest on a change (e.g. `20.0.1.1.0`) — the Store treats that as a new
  release and re-pulls the branch. Add a `migrations/20.0.1.1.0/` script alongside any schema
  change (see the main [README](README.md)).
- Since the repo is shared across the 3 branches, keep `icon.png`/`banner.gif`/`index.html`
  consistent across all of them unless a version genuinely looks different.
