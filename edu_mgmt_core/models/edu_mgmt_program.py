from odoo import api, fields, models

PROGRAM_LEVELS = [
    ('pre_primary', 'Pre-Primary (Playgroup / Nursery / Prep)'),
    ('primary', 'Primary (Class 1-5)'),
    ('middle', 'Middle (Class 6-8)'),
    ('secondary', 'Secondary (Matric / O-Level)'),
    ('higher_secondary', 'Higher Secondary (Intermediate / A-Level)'),
    ('diploma', 'Diploma / DAE / Certificate'),
    ('associate', 'Associate Degree (ADP)'),
    ('undergraduate', 'Undergraduate (BS / BBA / MBBS / BE)'),
    ('graduate', 'Graduate (MS / MPhil / MBA)'),
    ('doctoral', 'Doctoral (PhD)'),
    ('hifz', 'Hifz-ul-Quran / Nazra'),
    ('dars_e_nizami', 'Dars-e-Nizami'),
    ('short_course', 'Short Course'),
]


class EduMgmtProgram(models.Model):
    _name = 'edu.mgmt.program'
    _description = 'Program / Discipline'
    _inherit = ['mail.thread']
    _order = 'sequence, name'

    name = fields.Char(required=True, tracking=True,
                       help='e.g. Matric Science, FSc Pre-Medical, ICS, BS Computer Science')
    code = fields.Char(required=True, tracking=True)
    sequence = fields.Integer(default=10)
    level = fields.Selection(PROGRAM_LEVELS, required=True, default='primary', tracking=True)
    study_system = fields.Selection([
        ('annual', 'Annual'),
        ('term', 'Term Based'),
        ('semester', 'Semester'),
    ], required=True, default='annual')
    department_id = fields.Many2one('edu.mgmt.department')
    board_id = fields.Many2one('edu.mgmt.board', string='Examining Board / University')
    duration_years = fields.Float(string='Duration (Years)', default=1.0)
    total_credit_hours = fields.Float(compute='_compute_totals', store=True)
    class_ids = fields.One2many('edu.mgmt.class', 'program_id', string='Classes / Semesters')
    class_count = fields.Integer(compute='_compute_totals', store=True)
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
    description = fields.Html()

    _sql_constraints = [
        ('code_company_uniq', 'unique(code, company_id)', 'Program code must be unique per company.'),
    ]

    @api.depends('class_ids', 'class_ids.total_credit_hours')
    def _compute_totals(self):
        for program in self:
            program.class_count = len(program.class_ids)
            program.total_credit_hours = sum(program.class_ids.mapped('total_credit_hours'))
