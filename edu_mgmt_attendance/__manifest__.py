{
    'name': 'Education Management - Student Attendance',
    'version': '19.0.1.0.0',
    'summary': 'Daily and subject-wise student attendance, leave applications, short attendance, '
               'absent alerts to parents and monthly attendance register',
    'description': """
Education Management Student Attendance
============================
* Daily (class teacher) or subject / lecture wise attendance sheets per section
* Present, Absent, Late, Leave, Half Day with remarks
* Students are loaded automatically; approved leave applications are pre-filled
* Student leave applications with approval
* Attendance percentage per student and short attendance flag (75% board rule, configurable)
* E-mail alert to parents for absent students (extensible for SMS / WhatsApp gateways)
* Monthly attendance register (students x days) PDF and attendance analysis
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_core', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'security/edu_mgmt_attendance_security.xml',
        'data/edu_mgmt_attendance_mail_template.xml',
        'report/edu_mgmt_attendance_register_report.xml',
        'views/edu_mgmt_attendance_sheet_views.xml',
        'views/edu_mgmt_leave_request_views.xml',
        'views/edu_mgmt_student_views.xml',
        'views/res_config_settings_views.xml',
        'wizard/edu_mgmt_attendance_register_wizard_views.xml',
        'views/edu_mgmt_attendance_menus.xml',
    ],
    'installable': True,
    'application': False,
}
