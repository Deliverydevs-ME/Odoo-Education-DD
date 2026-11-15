from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    edu_mgmt_fee_journal_id = fields.Many2one(related='company_id.edu_mgmt_fee_journal_id', readonly=False)
    edu_mgmt_consumer_prefix = fields.Char(related='company_id.edu_mgmt_consumer_prefix', readonly=False)
    edu_mgmt_challan_bank_ids = fields.Many2many(related='company_id.edu_mgmt_challan_bank_ids', readonly=False)
    edu_mgmt_challan_note = fields.Text(related='company_id.edu_mgmt_challan_note', readonly=False)
    edu_mgmt_late_fee_product_id = fields.Many2one(related='company_id.edu_mgmt_late_fee_product_id', readonly=False)
    edu_mgmt_236i_enabled = fields.Boolean(related='company_id.edu_mgmt_236i_enabled', readonly=False)
    edu_mgmt_236i_threshold = fields.Monetary(related='company_id.edu_mgmt_236i_threshold', readonly=False)
    edu_mgmt_236i_tax_id = fields.Many2one(related='company_id.edu_mgmt_236i_tax_id', readonly=False)
    edu_mgmt_236i_tax_nonfiler_id = fields.Many2one(
        related='company_id.edu_mgmt_236i_tax_nonfiler_id', readonly=False)
