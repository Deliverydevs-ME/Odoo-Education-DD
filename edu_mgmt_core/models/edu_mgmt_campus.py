from odoo import fields, models

from .res_company import INSTITUTION_TYPES


class EduMgmtCampus(models.Model):
    _name = 'edu.mgmt.campus'
    _description = 'Campus / Branch'
    _inherit = ['mail.thread']
    _order = 'sequence, name'

    name = fields.Char(required=True, tracking=True)
    code = fields.Char(required=True, tracking=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    institution_type = fields.Selection(
        INSTITUTION_TYPES, required=True,
        default=lambda self: self.env.company.edu_mgmt_institution_type or 'school')
    partner_id = fields.Many2one('res.partner', string='Address')
    head_id = fields.Many2one('hr.employee', string='Principal / Campus Head', tracking=True)
    registration_no = fields.Char(string='Registration / Affiliation No.')
    board_id = fields.Many2one('edu.mgmt.board', string='Affiliated Board / University')
    phone = fields.Char()
    email = fields.Char()
    logo = fields.Image(max_width=512, max_height=512)

    _sql_constraints = [
        ('code_company_uniq', 'unique(code, company_id)', 'Campus code must be unique per company.'),
    ]
