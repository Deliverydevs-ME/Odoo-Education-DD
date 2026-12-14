from odoo import fields, models


class EduMgmtAdmissionRegister(models.Model):
    _inherit = 'edu.mgmt.admission.register'

    website_published = fields.Boolean(string='Show on Website', default=True)
    website_url = fields.Char(compute='_compute_website_url')

    def _compute_website_url(self):
        for reg in self:
            reg.website_url = f'/admission/apply/{reg.id}' if reg.id else False
