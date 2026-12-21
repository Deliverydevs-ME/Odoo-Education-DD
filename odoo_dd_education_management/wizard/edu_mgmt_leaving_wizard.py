from odoo import fields, models


class EduMgmtLeavingWizard(models.TransientModel):
    _name = 'edu.mgmt.leaving.wizard'
    _description = 'Issue School Leaving Certificate'

    student_ids = fields.Many2many('edu.mgmt.student', string='Students', required=True)
    leaving_date = fields.Date(required=True, default=fields.Date.context_today)
    reason = fields.Selection([
        ('completed', 'Course Completed'),
        ('transfer', 'Transfer / Migration'),
        ('relocation', 'Family Relocation'),
        ('fee_default', 'Struck Off - Fee Default'),
        ('absence', 'Struck Off - Long Absence'),
        ('disciplinary', 'Disciplinary'),
        ('personal', 'Personal / Parent Request'),
        ('other', 'Other'),
    ], required=True, default='transfer')
    conduct = fields.Selection([
        ('excellent', 'Excellent'),
        ('very_good', 'Very Good'),
        ('good', 'Good'),
        ('satisfactory', 'Satisfactory'),
    ], required=True, default='good')
    remarks = fields.Char()
    print_certificate = fields.Boolean(default=True)

    def action_confirm(self):
        self.ensure_one()
        reason_label = dict(self._fields['reason'].selection)[self.reason]
        if self.remarks:
            reason_label = f'{reason_label} - {self.remarks}'
        struck_off = self.reason in ('fee_default', 'absence', 'disciplinary')
        for student in self.student_ids:
            student.write({
                'state': 'struck_off' if struck_off else (
                    'graduated' if self.reason == 'completed' else 'left'),
                'leaving_date': self.leaving_date,
                'leaving_reason': reason_label,
                'conduct': self.conduct,
                'leaving_certificate_no': student.leaving_certificate_no
                or self.env['ir.sequence'].next_by_code('edu.mgmt.leaving.certificate'),
            })
            student.enrollment_ids.filtered(lambda e: e.state == 'enrolled').write({
                'state': 'completed' if self.reason == 'completed' else 'left'})
        if self.print_certificate:
            return self.env.ref('edu_mgmt_core.action_report_leaving_certificate').report_action(self.student_ids)
        return {'type': 'ir.actions.act_window_close'}
