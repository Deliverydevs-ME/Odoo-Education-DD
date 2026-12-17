{
    'name': 'Education Management - Timetable',
    'version': '19.0.1.0.0',
    'summary': 'Periods / bell schedule, weekly section timetables with teacher & room clash detection, '
               'teacher arrangements (substitutions)',
    'description': """
Education Management Timetable
===================
* Bell schedule: periods and breaks per shift (morning / evening), Friday short timings
* Weekly timetable per section with subject, teacher and room
* Automatic clash detection: a teacher or a room cannot be in two places at the same time
* Teacher arrangements / substitutions for absent teachers
* Printable section timetable and teacher timetable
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
        'report/edu_mgmt_timetable_reports.xml',
        'views/edu_mgmt_timing_views.xml',
        'views/edu_mgmt_timetable_views.xml',
        'views/edu_mgmt_substitution_views.xml',
        'views/edu_mgmt_timetable_menus.xml',
    ],
    'installable': True,
    'application': False,
}
