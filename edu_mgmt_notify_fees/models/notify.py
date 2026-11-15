from odoo import fields, models

DEFAULT_FEE_SMS = ('Dear Parent, fee of {student} for {period} is Rs. {amount}, due on {due_date}. '
                   'Challan # {challan}, Consumer # {consumer}. Please ignore if paid. - {school}')


class ResCompany(models.Model):
    _inherit = 'res.company'

    edu_mgmt_fee_sms_text = fields.Text(string='Fee Reminder Text', default=DEFAULT_FEE_SMS,
                                      help='Placeholders: {student} {period} {amount} {due_date} {challan} '
                                           '{consumer} {school}')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    edu_mgmt_fee_sms_text = fields.Text(related='company_id.edu_mgmt_fee_sms_text', readonly=False)


class AccountMove(models.Model):
    _inherit = 'account.move'

    def action_edu_mgmt_sms_reminder(self):
        Message = self.env['edu.mgmt.sms.message']
        messages = Message.browse()
        for move in self.filtered(lambda m: m.edu_mgmt_student_id and m._edu_mgmt_outstanding() > 0):
            student = move.edu_mgmt_student_id
            guardian = student.primary_guardian_id
            phone = guardian.phone or student.phone
            text = move.company_id.edu_mgmt_fee_sms_text or DEFAULT_FEE_SMS
            values = {
                'student': student.name, 'period': move.edu_mgmt_period or '',
                'amount': f'{move.edu_mgmt_payable_within_due:,.0f}',
                'due_date': fields.Date.to_string(move.invoice_date_due) if move.invoice_date_due else '',
                'challan': move.name, 'consumer': move.edu_mgmt_consumer_no or '', 'school': move.company_id.name,
            }
            for key, value in values.items():
                text = text.replace('{%s}' % key, value or '')
            messages |= Message._queue(phone, text, partner=guardian.partner_id or student.partner_id,
                                       student=student, origin=self.env._('Fee reminder'))
        messages.action_send()
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': self.env._('Fee reminders'),
                       'message': self.env._('%(sent)s sent, %(failed)s failed.',
                                             sent=len(messages.filtered(lambda m: m.state == 'sent')),
                                             failed=len(messages.filtered(lambda m: m.state == 'failed'))),
                       'type': 'info', 'next': {'type': 'ir.actions.act_window_close'}},
        }
