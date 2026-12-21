from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    edu_mgmt_fee_journal_id = fields.Many2one(
        'account.journal', string='Fee Journal', domain="[('type', '=', 'sale')]",
        help='Sales journal used for fee challans. Defaults to the first sales journal.')
    edu_mgmt_consumer_prefix = fields.Char(
        string='Consumer No. Prefix', default='1001',
        help='Prefix of the bank / 1-Bill consumer number printed on challans.')
    edu_mgmt_challan_bank_ids = fields.Many2many(
        'res.partner.bank', string='Collection Bank Accounts',
        help='Bank accounts printed on fee challans for deposit.')
    edu_mgmt_challan_note = fields.Text(
        string='Challan Instructions',
        default='Fee once paid is not refundable. Please pay before the due date to avoid fine. '
                'Keep the student copy as proof of payment.')
    edu_mgmt_late_fee_product_id = fields.Many2one('product.product', string='Late Fine Product')
    edu_mgmt_236i_enabled = fields.Boolean(string='Advance Tax u/s 236I')
    edu_mgmt_236i_threshold = fields.Monetary(
        string='236I Annual Fee Threshold', default=200000.0, currency_field='currency_id',
        help='Advance tax is collected when the annual fee of a student exceeds this amount.')
    edu_mgmt_236i_tax_id = fields.Many2one(
        'account.tax', string='236I Tax (Filer / ATL)', domain="[('type_tax_use', '=', 'sale')]")
    edu_mgmt_236i_tax_nonfiler_id = fields.Many2one(
        'account.tax', string='236I Tax (Non-Filer)', domain="[('type_tax_use', '=', 'sale')]")

    def _edu_mgmt_fee_journal(self):
        self.ensure_one()
        return self.edu_mgmt_fee_journal_id or self.env['account.journal'].search([
            ('type', '=', 'sale'), ('company_id', '=', self.id)], limit=1)
