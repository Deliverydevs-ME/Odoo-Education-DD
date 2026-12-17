{
    'name': 'Education Management - Dashboards',
    'version': '18.0.1.0.0',
    'summary': 'Interactive management dashboards: enrollment, admissions, fee collection, attendance, results, '
               'timetable, e-learning, library, transport, hostel and messaging KPIs with charts',
    'description': """
Education Management Dashboards
===============================
* Opens as the home page of the Education Management app
* Campus and academic year filters
* Overview: active students, new admissions, teachers, student-teacher ratio, students by program / class /
  campus / gender / quota, special status, section capacity
* Admissions: campaigns, funnel, quota-wise applications, seats vs admitted
* Fees: billed vs collected (6 months), outstanding, defaulters, collection rate, concessions, late fines,
  outstanding by class, top defaulters
* Attendance: today's attendance, sheets pending today, 2-week trend, section-wise attendance,
  short attendance, pending leave requests, most absent students
* Exams: pass rate, average, grade distribution, section and subject analysis, pass-rate trend, top 10
* Timetable: lectures today, arrangements, teacher workload
* E-learning, Library, Transport, Hostel and SMS / WhatsApp KPIs
* Every card and chart opens the underlying records; sections appear only for installed modules and allowed users
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_core', 'web', 'web_tour'],
    'data': [
        'views/edu_mgmt_dashboard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'edu_mgmt_dashboard/static/src/dashboard/**/*',
        ],
        'web.assets_tests': [
            'edu_mgmt_dashboard/static/tests/tours/*.js',
        ],
    },
    'installable': True,
    'application': False,
}
