from odoo import fields, models


class EduMgmtBoard(models.Model):
    _name = 'edu.mgmt.board'
    _description = 'Examination Board / Awarding Body'
    _order = 'board_type, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char()
    board_type = fields.Selection([
        ('bise', 'BISE (Provincial Board)'),
        ('federal', 'Federal Board'),
        ('private', 'Private Board'),
        ('international', 'International (Cambridge / IB / Edexcel)'),
        ('university', 'University / HEC'),
        ('technical', 'Technical Board'),
        ('wafaq', 'Wafaq / Deeni Board'),
        ('other', 'Other'),
    ], required=True, default='bise')
    state_id = fields.Many2one(
        'res.country.state', string='Province',
        domain="[('country_id.code', '=', 'PK')]")
    city = fields.Char()
    active = fields.Boolean(default=True)
