from odoo import fields, models


class EduMgmtStudent(models.Model):
    _inherit = 'edu.mgmt.student'

    edu_mgmt_user_id = fields.Many2one('res.users', string='Portal User', compute='_compute_edu_mgmt_user_id')
    edu_mgmt_course_ids = fields.Many2many('slide.channel.partner', compute='_compute_edu_mgmt_courses',
                                        string='Online Courses')
    edu_mgmt_course_count = fields.Integer(compute='_compute_edu_mgmt_courses')
    edu_mgmt_avg_completion = fields.Integer(string='Avg. Course Progress', compute='_compute_edu_mgmt_courses')
    edu_mgmt_submission_ids = fields.One2many('edu.mgmt.assignment.submission', 'student_id', string='Assignments')
    edu_mgmt_pending_assignments = fields.Integer(compute='_compute_edu_mgmt_assignments')

    def _compute_edu_mgmt_user_id(self):
        users = self.env['res.users'].sudo().search([('partner_id', 'in', self.partner_id.ids)])
        by_partner = {u.partner_id.id: u for u in users}
        for student in self:
            student.edu_mgmt_user_id = by_partner.get(student.partner_id.id, False)

    def _compute_edu_mgmt_courses(self):
        for student in self:
            members = self.env['slide.channel.partner'].sudo().search([
                ('partner_id', '=', student.partner_id.id), ('member_status', '!=', 'invited')])
            student.edu_mgmt_course_ids = members
            student.edu_mgmt_course_count = len(members)
            student.edu_mgmt_avg_completion = (sum(members.mapped('completion')) // len(members)) if members else 0

    def _compute_edu_mgmt_assignments(self):
        for student in self:
            student.edu_mgmt_pending_assignments = len(student.edu_mgmt_submission_ids.filtered(
                lambda s: s.state in ('pending', 'returned') and s.assignment_id.state == 'published'))

    def action_grant_portal_access(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Grant Portal Access'),
            'res_model': 'edu.mgmt.portal.access.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_student_ids': self.ids},
        }

    def action_view_courses(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Online Courses - %s', self.name),
            'res_model': 'slide.channel.partner',
            'view_mode': 'list',
            'domain': [('partner_id', '=', self.partner_id.id)],
            'context': {'create': False},
        }

    def action_view_submissions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Assignments - %s', self.name),
            'res_model': 'edu.mgmt.assignment.submission',
            'view_mode': 'list,form',
            'domain': [('student_id', '=', self.id)],
            'context': {'create': False},
        }
