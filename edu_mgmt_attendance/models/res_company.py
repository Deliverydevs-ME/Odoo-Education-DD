from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    edu_mgmt_min_attendance = fields.Float(
        string='Minimum Attendance %', default=75.0,
        help='Students below this percentage are flagged for short attendance '
             '(boards usually require 75% to sit in the annual examination).')
    edu_mgmt_notify_absent = fields.Boolean(
        string='Notify Parents of Absence', default=True,
        help='E-mail the primary guardian when a student is marked absent.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    edu_mgmt_min_attendance = fields.Float(related='company_id.edu_mgmt_min_attendance', readonly=False)
    edu_mgmt_notify_absent = fields.Boolean(related='company_id.edu_mgmt_notify_absent', readonly=False)
