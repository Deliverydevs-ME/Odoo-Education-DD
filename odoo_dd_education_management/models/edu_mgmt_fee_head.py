from odoo import api, fields, models


class EduMgmtFeeHead(models.Model):
    _name = 'edu.mgmt.fee.head'
    _description = 'Fee Head'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True, help='e.g. Tuition Fee, Admission Fee, Lab Charges')
    code = fields.Char()
    sequence = fields.Integer(default=10)
    head_type = fields.Selection([
        ('tuition', 'Tuition / Monthly'),
        ('admission', 'Admission / Registration'),
        ('annual', 'Annual / Session Charges'),
        ('exam', 'Examination'),
        ('lab', 'Lab / Computer'),
        ('transport', 'Transport'),
        ('hostel', 'Hostel'),
        ('library', 'Library'),
        ('security', 'Security Deposit (Refundable)'),
        ('fund', 'Funds (Sports / Welfare / Development)'),
        ('other', 'Other'),
    ], required=True, default='tuition')
    product_id = fields.Many2one(
        'product.product', string='Product', ondelete='restrict',
        help='Service product used on challans; its income account drives accounting.')
    is_refundable = fields.Boolean(string='Refundable')
    allow_concession = fields.Boolean(string='Concession Applicable', default=True)
    is_236i_taxable = fields.Boolean(
        string='Subject to 236I', default=True,
        help='Included in the annual fee for Section 236I advance tax.')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    @api.model_create_multi
    def create(self, vals_list):
        heads = super().create(vals_list)
        for head in heads.filtered(lambda h: not h.product_id):
            head.product_id = self.env['product.product'].create({
                'name': head.name,
                'default_code': head.code,
                'type': 'service',
                'sale_ok': True,
                'purchase_ok': False,
                'list_price': 0.0,
                'taxes_id': [(5, 0, 0)],
                'company_id': head.company_id.id,
            })
        if any(h.is_refundable for h in heads):
            heads.filtered('is_refundable').write({'allow_concession': False, 'is_236i_taxable': False})
        return heads
