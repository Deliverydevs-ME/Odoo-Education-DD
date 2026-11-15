from odoo import api, fields, models


class EduMgmtEnrollment(models.Model):
    _inherit = 'edu.mgmt.enrollment'

    def _edu_mgmt_lms_channels(self):
        return self.env['slide.channel'].sudo().search([('edu_mgmt_section_ids', 'in', self.section_id.ids)])

    def write(self, vals):
        res = super().write(vals)
        if {'state', 'section_id', 'elective_subject_ids'} & set(vals):
            self._edu_mgmt_lms_channels()._edu_mgmt_sync_members()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.filtered(lambda e: e.state == 'enrolled')._edu_mgmt_lms_channels()._edu_mgmt_sync_members()
        return records


class EduMgmtSection(models.Model):
    _inherit = 'edu.mgmt.section'

    edu_mgmt_channel_ids = fields.Many2many(
        'slide.channel', 'edu_mgmt_section_slide_channel_rel', 'section_id', 'channel_id', string='Online Courses')
