from odoo import api, fields, models

PERIODS_PER_YEAR = {'monthly': 12, 'quarterly': 4, 'semester': 2, 'annual': 1}


class EduMgmtFeeStructure(models.Model):
    _name = 'edu.mgmt.fee.structure'
    _description = 'Fee Structure'
    _inherit = ['mail.thread']
    _order = 'academic_year_id desc, name'

    name = fields.Char(required=True, tracking=True, help='e.g. Class 9 Science - Monthly 2026-27')
    academic_year_id = fields.Many2one(
        'edu.mgmt.academic.year', required=True, tracking=True,
        default=lambda self: self.env['edu.mgmt.academic.year']._get_current())
    program_id = fields.Many2one('edu.mgmt.program')
    class_ids = fields.Many2many('edu.mgmt.class', string='Classes / Semesters',
                                domain="[('program_id', '=?', program_id)]")
    campus_id = fields.Many2one('edu.mgmt.campus', help='Leave empty for all campuses.')
    category_id = fields.Many2one('edu.mgmt.student.category', string='Quota',
                                  help='Only for students of this quota, e.g. Self Finance. Empty = all.')
    billing_cycle = fields.Selection([
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('semester', 'Per Semester'),
        ('annual', 'Annual'),
    ], required=True, default='monthly', tracking=True)
    line_ids = fields.One2many('edu.mgmt.fee.structure.line', 'structure_id', string='Fee Heads', copy=True)
    amount_per_period = fields.Monetary(compute='_compute_amounts', store=True,
                                        string='Recurring per Challan')
    amount_annual = fields.Monetary(compute='_compute_amounts', store=True, string='Estimated Annual Fee')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    active = fields.Boolean(default=True)

    @api.depends('line_ids.amount', 'line_ids.charge_on', 'billing_cycle')
    def _compute_amounts(self):
        for structure in self:
            recurring = sum(structure.line_ids.filtered(lambda l: l.charge_on == 'every').mapped('amount'))
            yearly = sum(structure.line_ids.filtered(
                lambda l: l.charge_on in ('session', 'once') and l.head_id.is_236i_taxable).mapped('amount'))
            structure.amount_per_period = recurring
            structure.amount_annual = recurring * PERIODS_PER_YEAR[structure.billing_cycle] + yearly

    def _annual_taxable_amount(self):
        self.ensure_one()
        recurring = sum(self.line_ids.filtered(
            lambda l: l.charge_on == 'every' and l.head_id.is_236i_taxable).mapped('amount'))
        yearly = sum(self.line_ids.filtered(
            lambda l: l.charge_on in ('session', 'once') and l.head_id.is_236i_taxable).mapped('amount'))
        return recurring * PERIODS_PER_YEAR[self.billing_cycle] + yearly

    @api.model
    def _find_for_enrollment(self, enrollment):
        """Most specific active structure matching the enrollment (quota and campus beat generic)."""
        student = enrollment.student_id
        candidates = self.search([
            ('academic_year_id', '=', enrollment.academic_year_id.id),
            ('class_ids', 'in', enrollment.class_id.id),
            ('company_id', '=', enrollment.company_id.id or self.env.company.id),
        ]).filtered(lambda s: (not s.campus_id or s.campus_id == enrollment.campus_id)
                    and (not s.category_id or s.category_id == student.category_id))
        return candidates.sorted(lambda s: (bool(s.category_id), bool(s.campus_id)), reverse=True)[:1]


class EduMgmtFeeStructureLine(models.Model):
    _name = 'edu.mgmt.fee.structure.line'
    _description = 'Fee Structure Line'
    _order = 'structure_id, sequence, id'

    sequence = fields.Integer(default=10)
    structure_id = fields.Many2one('edu.mgmt.fee.structure', required=True, ondelete='cascade', index=True)
    head_id = fields.Many2one('edu.mgmt.fee.head', required=True, ondelete='restrict')
    amount = fields.Monetary(required=True)
    currency_id = fields.Many2one(related='structure_id.currency_id')
    charge_on = fields.Selection([
        ('every', 'Every Challan'),
        ('session', 'Once per Session'),
        ('once', 'Once (New Students)'),
    ], required=True, default='every',
        help='Every Challan: tuition, transport.\n'
             'Once per Session: annual charges, exam fee - charged on the first challan of the session.\n'
             'Once: admission fee, security deposit - charged only on the very first challan.')
