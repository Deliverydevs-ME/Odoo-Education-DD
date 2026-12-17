{
    'name': 'Education Management - Examinations & Results',
    'version': '18.0.1.0.0',
    'summary': 'Exams, date sheets, marks entry, grading (BISE / HEC GPA / Cambridge), results with '
               'positions, GPA & CGPA, DMC, tabulation sheet, roll number slips and transcripts',
    'description': """
Education Management Examinations & Results
================================
* Grading scales: BISE / school (A1 - F, 33% pass), HEC 4.0 GPA (50% pass), Cambridge (A* - U)
* Exam types: monthly test, mid term, final term, send-up, semester mid / final ...
* Exam sessions for several sections; papers generated from the scheme of studies
* Date sheet with date, time, room and invigilator; roll number slips
* Theory + practical marks entry per paper (award list), absent handling
* Results: totals, percentage, grade, GPA (credit hour weighted), CGPA across semesters
* Pass / Fail / Supplementary (fail in up to N subjects)
* Section and class positions
* DMC / result card, tabulation sheet, award list and student transcript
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
        'security/edu_mgmt_exam_security.xml',
        'data/edu_mgmt_grading_data.xml',
        'data/edu_mgmt_exam_type_data.xml',
        'report/edu_mgmt_exam_reports.xml',
        'report/edu_mgmt_exam_templates.xml',
        'views/edu_mgmt_grading_views.xml',
        'views/edu_mgmt_exam_views.xml',
        'views/edu_mgmt_exam_paper_views.xml',
        'views/edu_mgmt_exam_result_views.xml',
        'views/edu_mgmt_student_views.xml',
        'views/edu_mgmt_exam_menus.xml',
    ],
    'installable': True,
    'application': False,
}
