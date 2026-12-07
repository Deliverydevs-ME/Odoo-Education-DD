from odoo import api, fields, models


class EduMgmtSubject(models.Model):
    _name = 'edu.mgmt.subject'
    _description = 'Subject / Course'
    _order = 'name'

    name = fields.Char(required=True, translate=True, help='e.g. Mathematics, Islamiyat, Data Structures')
    code = fields.Char(required=True, help='e.g. MATH-9, CS-201')
    subject_type = fields.Selection([
        ('theory', 'Theory'),
        ('practical', 'Practical / Lab'),
        ('both', 'Theory + Practical'),
        ('project', 'Project / Thesis'),
        ('activity', 'Co-curricular Activity'),
    ], required=True, default='theory')
    category = fields.Selection([
        ('core', 'Core / Major'),
        ('compulsory', 'General Compulsory (English, Urdu, Islamiyat, Pak Studies)'),
        ('elective', 'Elective'),
        ('minor', 'Minor / Allied'),
        ('religious', 'Religious (Islamiyat / Ethics / Nazra)'),
    ], default='core')
    credit_hours_theory = fields.Float(string='Credit Hours (Theory)')
    credit_hours_lab = fields.Float(string='Credit Hours (Lab)')
    credit_hours = fields.Float(compute='_compute_credit_hours', store=True)
    department_id = fields.Many2one('edu.mgmt.department')
    max_marks = fields.Float(default=100.0)
    pass_marks = fields.Float(default=33.0, help='33% is the Pakistani board standard.')
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
    description = fields.Text()

    _sql_constraints = [
        ('code_company_uniq', 'unique(code, company_id)', 'Subject code must be unique per company.'),
    ]

    @api.depends('credit_hours_theory', 'credit_hours_lab')
    def _compute_credit_hours(self):
        for subject in self:
            subject.credit_hours = subject.credit_hours_theory + subject.credit_hours_lab
