from odoo import api, fields, models


class EduMgmtStudent(models.Model):
    _inherit = 'edu.mgmt.student'

    edu_mgmt_result_ids = fields.One2many('edu.mgmt.exam.result', 'student_id', string='Results')
    edu_mgmt_cgpa = fields.Float(string='CGPA', compute='_compute_edu_mgmt_cgpa', digits=(16, 2))
    edu_mgmt_last_percentage = fields.Float(string='Last Result %', compute='_compute_edu_mgmt_cgpa', digits=(16, 2))

    @api.depends('edu_mgmt_result_ids.state', 'edu_mgmt_result_ids.cgpa')
    def _compute_edu_mgmt_cgpa(self):
        for student in self:
            published = student.edu_mgmt_result_ids.filtered(lambda r: r.state == 'published').sorted(
                lambda r: (r.exam_id.date_start, r.id))
            finals = published.filtered('is_final')
            student.edu_mgmt_cgpa = finals[-1:].cgpa
            student.edu_mgmt_last_percentage = published[-1:].percentage

    def _edu_mgmt_transcript_results(self):
        self.ensure_one()
        return self.edu_mgmt_result_ids.filtered(lambda r: r.state == 'published' and r.is_final).sorted(
            lambda r: (r.exam_id.date_start, r.id))

    def action_view_results(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Results - %s', self.name),
            'res_model': 'edu.mgmt.exam.result',
            'view_mode': 'list,form',
            'domain': [('student_id', '=', self.id)],
            'context': {'create': False},
        }
