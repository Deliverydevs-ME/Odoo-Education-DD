from odoo import api, fields, models


class SlideChannel(models.Model):
    _inherit = 'slide.channel'

    edu_mgmt_section_ids = fields.Many2many(
        'edu.mgmt.section', 'edu_mgmt_section_slide_channel_rel', 'channel_id', 'section_id',
        string='Sections', help='Students actively enrolled in these sections are enrolled automatically.')
    edu_mgmt_subject_id = fields.Many2one(
        'edu.mgmt.subject', string='Subject',
        help='Only students registered for this subject (incl. electives) are enrolled.')
    edu_mgmt_teacher_id = fields.Many2one('hr.employee', string='Teacher', domain="[('edu_mgmt_is_teacher', '=', True)]")
    edu_mgmt_auto_sync = fields.Boolean(string='Auto Enroll Section Students', default=True)
    edu_mgmt_student_count = fields.Integer(string='Linked Students', compute='_compute_edu_mgmt_student_count')

    @api.depends('edu_mgmt_section_ids', 'edu_mgmt_subject_id')
    def _compute_edu_mgmt_student_count(self):
        for channel in self:
            channel.edu_mgmt_student_count = len(channel._edu_mgmt_target_students())

    def _edu_mgmt_target_students(self):
        self.ensure_one()
        if not self.edu_mgmt_section_ids:
            return self.env['edu.mgmt.student']
        enrollments = self.env['edu.mgmt.enrollment'].sudo().search([
            ('section_id', 'in', self.edu_mgmt_section_ids.ids), ('state', '=', 'enrolled')])
        if self.edu_mgmt_subject_id:
            enrollments = enrollments.filtered(lambda e: self.edu_mgmt_subject_id in e.subject_ids)
        return enrollments.student_id

    def _edu_mgmt_sync_members(self):
        """Enroll current section students and remove students who are no longer enrolled.

        Only partners belonging to Education Management students are removed; manually added members
        (teachers, guests) are never touched.
        """
        Student = self.env['edu.mgmt.student'].sudo()
        for channel in self.sudo().filtered(lambda c: c.edu_mgmt_auto_sync and c.edu_mgmt_section_ids):
            target = channel._edu_mgmt_target_students().partner_id
            current = channel.channel_partner_ids.partner_id
            to_add = target - current
            if to_add:
                channel._action_add_members(to_add)
            student_partners = Student.search([('partner_id', 'in', current.ids)]).partner_id
            to_remove = (current & student_partners) - target
            if to_remove:
                channel._remove_membership(to_remove.ids)
        return True

    @api.model_create_multi
    def create(self, vals_list):
        channels = super().create(vals_list)
        channels._edu_mgmt_sync_members()
        return channels

    def write(self, vals):
        res = super().write(vals)
        if {'edu_mgmt_section_ids', 'edu_mgmt_subject_id', 'edu_mgmt_auto_sync'} & set(vals):
            self._edu_mgmt_sync_members()
        return res

    def action_edu_mgmt_sync(self):
        self._edu_mgmt_sync_members()
        return True
