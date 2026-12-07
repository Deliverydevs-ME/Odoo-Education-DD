from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EduMgmtAcademicYear(models.Model):
    _name = 'edu.mgmt.academic.year'
    _description = 'Academic Year / Session'
    _order = 'date_start desc'

    name = fields.Char(required=True, help='e.g. 2026-27 or Session 2026-2030')
    code = fields.Char()
    date_start = fields.Date(required=True)
    date_end = fields.Date(required=True)
    is_current = fields.Boolean(string='Current', copy=False)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    term_ids = fields.One2many('edu.mgmt.academic.term', 'academic_year_id', string='Terms / Semesters')

    _sql_constraints = [
        ('name_company_uniq', 'unique(name, company_id)', 'Academic year name must be unique per company.'),
    ]

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for year in self:
            if year.date_start >= year.date_end:
                raise ValidationError(self.env._('The start date must be before the end date.'))

    def action_set_current(self):
        self.ensure_one()
        self.search([('company_id', '=', self.company_id.id), ('id', '!=', self.id)]).is_current = False
        self.is_current = True

    @api.model
    def _get_current(self, company=None):
        company = company or self.env.company
        return self.search([('company_id', '=', company.id), ('is_current', '=', True)], limit=1)


class EduMgmtAcademicTerm(models.Model):
    _name = 'edu.mgmt.academic.term'
    _description = 'Academic Term / Semester'
    _order = 'academic_year_id desc, date_start'

    name = fields.Char(required=True, help='e.g. Fall 2026, 1st Term, Mid Term')
    term_type = fields.Selection([
        ('term', 'Term'),
        ('semester', 'Semester'),
        ('quarter', 'Quarter'),
        ('trimester', 'Trimester'),
        ('annual', 'Annual'),
        ('summer', 'Summer Session'),
    ], default='term', required=True)
    academic_year_id = fields.Many2one(
        'edu.mgmt.academic.year', required=True, ondelete='cascade', index=True)
    date_start = fields.Date(required=True)
    date_end = fields.Date(required=True)
    company_id = fields.Many2one(related='academic_year_id.company_id', store=True)

    @api.constrains('date_start', 'date_end', 'academic_year_id')
    def _check_dates(self):
        for term in self:
            if term.date_start >= term.date_end:
                raise ValidationError(self.env._('The start date must be before the end date.'))
            year = term.academic_year_id
            if term.date_start < year.date_start or term.date_end > year.date_end:
                raise ValidationError(self.env._(
                    'Term "%(term)s" must lie within the academic year %(year)s.',
                    term=term.name, year=year.name))
