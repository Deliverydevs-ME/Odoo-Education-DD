{
    'name': 'Education Management - Fees, Challans & Concessions',
    'version': '19.0.1.0.0',
    'summary': 'Fee structures, monthly / semester fee challans, concessions, late fines, '
               'Section 236I advance tax and defaulters, fully integrated with Accounting',
    'description': """
Education Management Fees
==============
* Fee heads (Admission, Tuition, Annual Charges, Lab, Exam, Transport, Security ...) mapped to products
* Fee structures per class / program / session / quota with billing cycle
  (monthly, quarterly, semester, annual) and "charge once" / "once per session" heads
* Concessions & scholarships: sibling discount (2nd, 3rd child), Hafiz-e-Quran, orphan, staff child,
  merit and need based, fixed or percentage, per fee head, with validity dates
* Fee generation batches: one click challans for whole sections / classes (posted customer invoices)
* 3-part bank challan (Bank / Institution / Student copy) with consumer number, arrears,
  "payable within due date" and "payable after due date" amounts
* Automatic late payment fine after due date (daily scheduled action)
* Advance income tax u/s 236I when annual fee exceeds the threshold (filer / non-filer rates)
* Student fee ledger and fee defaulters list
""",
    'author': 'Education Management',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_core', 'account_accountant', 'accountant'],
    'data': [
        'security/ir.model.access.csv',
        'security/edu_mgmt_fees_security.xml',
        'data/edu_mgmt_fees_data.xml',
        'data/edu_mgmt_fees_cron.xml',
        'report/edu_mgmt_fee_challan_report.xml',
        'views/edu_mgmt_fee_head_views.xml',
        'views/edu_mgmt_fee_structure_views.xml',
        'views/edu_mgmt_fee_concession_views.xml',
        'views/edu_mgmt_fee_batch_views.xml',
        'views/account_move_views.xml',
        'views/edu_mgmt_student_views.xml',
        'views/res_config_settings_views.xml',
        'views/edu_mgmt_fees_menus.xml',
    ],
    'assets': {
        'web.assets_tests': ['edu_mgmt_fees/static/tests/tours/*.js'],
    },
    'installable': True,
    'application': False,
}
