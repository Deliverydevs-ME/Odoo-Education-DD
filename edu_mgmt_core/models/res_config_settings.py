from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    edu_mgmt_institution_type = fields.Selection(
        related='company_id.edu_mgmt_institution_type', readonly=False)
    edu_mgmt_validate_cnic = fields.Boolean(
        related='company_id.edu_mgmt_validate_cnic', readonly=False)
    edu_mgmt_registration_no = fields.Char(
        related='company_id.edu_mgmt_registration_no', readonly=False)
