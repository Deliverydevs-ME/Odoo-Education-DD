{
    'name': 'Education Management - LMS (eLearning, Assignments & Live Classes)',
    'version': '18.0.1.0.0',
    'summary': 'Online learning on top of Odoo eLearning: section-linked courses with automatic enrollment, '
               'assignments & submissions, live classes (Zoom / Meet / Teams), student & parent portal',
    'description': """
Education Management LMS
=============
Built on Odoo eLearning (website_slides): videos, documents, articles and quizzes stay native.

* Link eLearning courses to sections and subjects: enrolled students are added (and removed) automatically
* Portal access for students with registration-number login and printable credential slips
* Assignments with deadline, marks, attachments; students submit from the portal; late detection;
  grading with feedback or return for resubmission
* Live classes with Zoom / Google Meet / MS Teams / Jitsi links and recordings
* "My Learning" portal for students and parents: course progress, pending assignments, upcoming classes
* Course completion certificate
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_core', 'website_slides', 'portal'],
    'data': [
        'security/ir.model.access.csv',
        'security/edu_mgmt_lms_security.xml',
        'report/edu_mgmt_lms_reports.xml',
        'views/slide_channel_views.xml',
        'views/edu_mgmt_assignment_views.xml',
        'views/edu_mgmt_live_class_views.xml',
        'views/edu_mgmt_student_views.xml',
        'wizard/edu_mgmt_portal_access_wizard_views.xml',
        'views/edu_mgmt_lms_portal_templates.xml',
        'views/edu_mgmt_lms_menus.xml',
    ],
    'installable': True,
    'application': False,
}
