from odoo import api, fields, models


class EduMgmtClass(models.Model):
    _name = 'edu.mgmt.class'
    _description = 'Class / Grade / Semester'
    _order = 'program_id, sequence, id'

    name = fields.Char(required=True, help='e.g. Class 9, 1st Year, Semester 3, Hifz Level 1')
    code = fields.Char()
    sequence = fields.Integer(default=10, help='Order inside the program, used for promotions.')
    program_id = fields.Many2one('edu.mgmt.program', required=True, ondelete='cascade', index=True)
    level = fields.Selection(related='program_id.level', store=True)
    next_class_id = fields.Many2one(
        'edu.mgmt.class', string='Promote To',
        help='Default class students are promoted to. Leave empty for the final class.')
    subject_line_ids = fields.One2many('edu.mgmt.class.subject', 'class_id', string='Scheme of Studies')
    total_credit_hours = fields.Float(compute='_compute_total_credit_hours', store=True)
    section_ids = fields.One2many('edu.mgmt.section', 'class_id', string='Sections')
    company_id = fields.Many2one(related='program_id.company_id', store=True)
    active = fields.Boolean(default=True)

    @api.depends('subject_line_ids.credit_hours')
    def _compute_total_credit_hours(self):
        for rec in self:
            rec.total_credit_hours = sum(rec.subject_line_ids.mapped('credit_hours'))

    @api.depends('name', 'program_id.code')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.program_id.code} / {rec.name}' if rec.program_id else rec.name


class EduMgmtClassSubject(models.Model):
    _name = 'edu.mgmt.class.subject'
    _description = 'Scheme of Studies Line'
    _order = 'class_id, sequence, id'

    sequence = fields.Integer(default=10)
    class_id = fields.Many2one('edu.mgmt.class', required=True, ondelete='cascade', index=True)
    subject_id = fields.Many2one('edu.mgmt.subject', required=True, ondelete='restrict')
    requirement = fields.Selection([
        ('compulsory', 'Compulsory'),
        ('elective', 'Elective'),
    ], required=True, default='compulsory')
    elective_group = fields.Char(help='Students pick one subject per elective group, '
                                      'e.g. "Biology / Computer Science".')
    credit_hours = fields.Float(compute='_compute_credit_hours', store=True, readonly=False)
    max_marks = fields.Float(compute='_compute_max_marks', store=True, readonly=False)

    _sql_constraints = [
        ('class_subject_uniq', 'unique(class_id, subject_id)', 'A subject can only appear once in a class scheme of studies.'),
    ]

    @api.depends('subject_id')
    def _compute_credit_hours(self):
        for line in self:
            line.credit_hours = line.subject_id.credit_hours

    @api.depends('subject_id')
    def _compute_max_marks(self):
        for line in self:
            line.max_marks = line.subject_id.max_marks
