from odoo import fields, models

DESIGNATIONS = [
    ('teacher', 'Teacher'),
    ('senior_teacher', 'Senior Teacher'),
    ('subject_specialist', 'Subject Specialist'),
    ('head_teacher', 'Head Teacher / Coordinator'),
    ('lecturer', 'Lecturer'),
    ('assistant_professor', 'Assistant Professor'),
    ('associate_professor', 'Associate Professor'),
    ('professor', 'Professor'),
    ('visiting', 'Visiting Faculty'),
    ('qari', 'Qari / Mualim'),
    ('lab_assistant', 'Lab Assistant / Demonstrator'),
]


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    edu_mgmt_is_teacher = fields.Boolean(string='Is Teacher / Faculty')
    edu_mgmt_teacher_code = fields.Char(string='Faculty Code')
    edu_mgmt_designation = fields.Selection(DESIGNATIONS, string='Academic Designation')
    edu_mgmt_department_id = fields.Many2one('edu.mgmt.department', string='Academic Department')
    edu_mgmt_qualification = fields.Char(string='Highest Qualification')
    edu_mgmt_specialization = fields.Char(string='Specialization')
    edu_mgmt_hec_approved_supervisor = fields.Boolean(string='HEC Approved Supervisor')
    edu_mgmt_subject_ids = fields.Many2many('edu.mgmt.subject', string='Subjects Taught')
    edu_mgmt_section_ids = fields.One2many('edu.mgmt.section', 'class_teacher_id', string='Class Teacher Of')


class HrEmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    # Same names as hr.employee: the public SQL view picks them up automatically,
    # so teachers can be selected and filtered by non-HR education users.
    edu_mgmt_is_teacher = fields.Boolean(string='Is Teacher / Faculty', readonly=True)
    edu_mgmt_teacher_code = fields.Char(string='Faculty Code', readonly=True)
    edu_mgmt_designation = fields.Selection(DESIGNATIONS, string='Academic Designation', readonly=True)
    edu_mgmt_department_id = fields.Many2one('edu.mgmt.department', string='Academic Department', readonly=True)
