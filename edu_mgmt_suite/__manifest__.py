{
    'name': 'Education Management - Complete Suite (School, College & University ERP + LMS)',
    'version': '18.0.1.0.0',
    'summary': 'All-in-one education suite for Pakistan: admissions, fees & challans, attendance, timetable, '
               'exams & results, LMS, library, transport, hostel, online admissions, SMS / WhatsApp',
    'description': """
Education Management Complete
==================
Installs the complete Education Management suite in one click. Every module can also be installed on its own.
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.gif'],
    'depends': [
        'edu_mgmt_core',
        'edu_mgmt_admission',
        'edu_mgmt_admission_website',
        'edu_mgmt_fees',
        'edu_mgmt_timetable',
        'edu_mgmt_attendance',
        'edu_mgmt_exam',
        'edu_mgmt_lms',
        'edu_mgmt_library',
        'edu_mgmt_transport',
        'edu_mgmt_hostel',
        'edu_mgmt_notify',
        'edu_mgmt_dashboard',
    ],
    'installable': True,
    'application': True,
}
