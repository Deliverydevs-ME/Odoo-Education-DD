{
    'name': 'Education Management - Education Core',
    'version': '18.0.1.0.0',
    'summary': 'School, College & University management core: campuses, programs, '
               'classes, sections, subjects, students, guardians, teachers, enrollments',
    'description': """
Education Management Education Core
========================
Foundation of the Education Management suite for schools, colleges, universities,
academies and madaris (built with Pakistani institutions in mind).

* Multi-campus, multi-company
* Institution types: School, College, University, Academy, Madrasa
* Academic years with terms / semesters
* Faculties & departments
* Programs (Primary, Matric, FSc/ICS/FA, O/A Level, BS, MS, PhD, Hifz ...)
* Classes / Semesters with scheme of studies (compulsory & elective subjects, credit hours)
* Sections with shift (morning / evening / weekend) and gender (boys / girls / co-education)
* Students with B-Form / CNIC, father name, domicile, religion, Hafiz-e-Quran, disability, orphan
* Guardians with CNIC, occupation, income and relation
* Enrollments with roll numbers, electives, promotions & repeats
* Teachers on top of HR employees
* School Leaving Certificate (SLC) and Student ID card
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['base', 'mail', 'hr'],
    'data': [
        'security/edu_mgmt_security.xml',
        'security/ir.model.access.csv',
        'data/edu_mgmt_sequence_data.xml',
        'data/edu_mgmt_board_data.xml',
        'data/edu_mgmt_student_category_data.xml',
        'views/edu_mgmt_campus_views.xml',
        'views/edu_mgmt_academic_year_views.xml',
        'views/edu_mgmt_department_views.xml',
        'views/edu_mgmt_program_views.xml',
        'views/edu_mgmt_subject_views.xml',
        'views/edu_mgmt_class_views.xml',
        'views/edu_mgmt_section_views.xml',
        'views/edu_mgmt_guardian_views.xml',
        'views/edu_mgmt_student_views.xml',
        'views/edu_mgmt_enrollment_views.xml',
        'views/hr_employee_views.xml',
        'views/res_config_settings_views.xml',
        'wizard/edu_mgmt_promotion_wizard_views.xml',
        'wizard/edu_mgmt_leaving_wizard_views.xml',
        'report/edu_mgmt_reports.xml',
        'report/edu_mgmt_id_card_template.xml',
        'report/edu_mgmt_leaving_certificate_template.xml',
        'views/edu_mgmt_menus.xml',
    ],
    'installable': True,
    'application': True,
}
