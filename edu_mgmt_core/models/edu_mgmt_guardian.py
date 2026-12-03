from odoo import api, fields, models

from .utils import check_cnic, normalize_cnic

RELATIONS = [
    ('father', 'Father'),
    ('mother', 'Mother'),
    ('brother', 'Brother'),
    ('sister', 'Sister'),
    ('grandfather', 'Grandfather'),
    ('grandmother', 'Grandmother'),
    ('uncle', 'Uncle'),
    ('aunt', 'Aunt'),
    ('husband', 'Husband'),
    ('other', 'Other'),
]


class EduMgmtGuardian(models.Model):
    _name = 'edu.mgmt.guardian'
    _description = 'Guardian / Parent'
    _inherits = {'res.partner': 'partner_id'}
    _check_inherits_access = False  # Odoo 20: own ir.access rows decide, as in Odoo 19
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    partner_id = fields.Many2one('res.partner', required=True, ondelete='restrict', index=True)
    cnic = fields.Char(string='CNIC', tracking=True)
    occupation = fields.Char()
    employer = fields.Char(string='Organization / Employer')
    monthly_income = fields.Monetary(currency_field='es_currency_id',
                                     help='Used for need-based scholarships and fee concessions.')
    es_currency_id = fields.Many2one(
        'res.currency', default=lambda self: self.env.company.currency_id)
    education = fields.Char(string='Qualification')
    is_tax_filer = fields.Boolean(
        string='Active Tax Payer (ATL)',
        help='Active Taxpayer List status, used for withholding tax on fee (Section 236I).')
    ntn = fields.Char(string='NTN')
    student_link_ids = fields.One2many('edu.mgmt.student.guardian', 'guardian_id', string='Children')
    student_count = fields.Integer(compute='_compute_student_count')
    active = fields.Boolean(default=True)

    @api.depends('student_link_ids')
    def _compute_student_count(self):
        for guardian in self:
            guardian.student_count = len(guardian.student_link_ids)

    @api.constrains('cnic')
    def _check_cnic(self):
        for guardian in self:
            check_cnic(self.env, guardian.cnic, self.env._('Guardian CNIC'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('cnic'):
                vals['cnic'] = normalize_cnic(vals['cnic'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('cnic'):
            vals['cnic'] = normalize_cnic(vals['cnic'])
        return super().write(vals)

    def action_view_students(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Children'),
            'res_model': 'edu.mgmt.student',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.student_link_ids.student_id.ids)],
        }


class EduMgmtStudentGuardian(models.Model):
    _name = 'edu.mgmt.student.guardian'
    _description = 'Student Guardian Relation'
    _order = 'is_primary desc, id'

    student_id = fields.Many2one('edu.mgmt.student', required=True, ondelete='cascade', index=True)
    guardian_id = fields.Many2one('edu.mgmt.guardian', required=True, ondelete='restrict', index=True)
    relation = fields.Selection(RELATIONS, required=True, default='father')
    is_primary = fields.Boolean(string='Primary / Fee Payer')
    lives_with = fields.Boolean(string='Student Lives With', default=True)
    phone = fields.Char(related='guardian_id.phone')
    cnic = fields.Char(related='guardian_id.cnic')

    _student_guardian_uniq = models.Constraint(
        'unique(student_id, guardian_id)', 'This guardian is already linked to the student.')
