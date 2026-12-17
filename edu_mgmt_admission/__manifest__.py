{
    'name': 'Education Management - Admissions & Merit Lists',
    'version': '18.0.1.0.0',
    'summary': 'Admission campaigns, quotas, entry tests, merit lists and one-click admission',
    'description': """
Education Management Admissions
====================
* Admission campaigns per program / class / campus / session
* Seat quotas: Open Merit, Self Finance, Hafiz-e-Quran, Sports, Special Persons, Minority, Rural ...
* Applications with B-Form / CNIC, father CNIC, domicile and previous qualifications
  (Matric / SSC, Intermediate / HSSC, O-Level, A-Level, Bachelor ...)
* Weighted merit formula (SSC %, HSSC %, entry test, interview) with Hafiz-e-Quran bonus
* Minimum eligibility percentage (e.g. HEC 45% rule)
* Entry test roll numbers and admit cards
* Quota-wise merit lists (1st, 2nd, 3rd list) with waiting list
* One-click admission: creates student, guardian (re-used by CNIC for siblings) and enrollment
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_core'],
    'data': [
        'security/ir.model.access.csv',
        'data/edu_mgmt_admission_sequence_data.xml',
        'report/edu_mgmt_admission_reports.xml',
        'views/edu_mgmt_admission_register_views.xml',
        'views/edu_mgmt_admission_application_views.xml',
        'wizard/edu_mgmt_admission_admit_wizard_views.xml',
        'views/edu_mgmt_admission_menus.xml',
    ],
    'installable': True,
    'application': False,
}
