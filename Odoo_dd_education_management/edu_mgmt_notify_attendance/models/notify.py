from odoo import fields, models

DEFAULT_ABSENT_SMS = ('Dear Parent, {student} ({class}) was absent today {date}. '
                      'If on leave, please inform the class teacher. - {school}')


class ResCompany(models.Model):
    _inherit = 'res.company'

    edu_mgmt_absent_sms = fields.Boolean(string='SMS / WhatsApp Absent Alerts', default=True)
    edu_mgmt_absent_sms_text = fields.Text(string='Absent Alert Text', default=DEFAULT_ABSENT_SMS,
                                         help='Placeholders: {student} {class} {date} {subject} {school}')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    edu_mgmt_absent_sms = fields.Boolean(related='company_id.edu_mgmt_absent_sms', readonly=False)
    edu_mgmt_absent_sms_text = fields.Text(related='company_id.edu_mgmt_absent_sms_text', readonly=False)


class EduMgmtAttendanceLine(models.Model):
    _inherit = 'edu.mgmt.attendance.line'

    def _notify_absent(self):
        pending = self.filtered(lambda l: not l.absent_notified)
        res = super()._notify_absent()
        Message = self.env['edu.mgmt.sms.message']
        for line in pending:
            company = line.sheet_id.company_id or self.env.company
            if not company.edu_mgmt_absent_sms or not line.guardian_id.phone:
                continue
            text = (company.edu_mgmt_absent_sms_text or DEFAULT_ABSENT_SMS)
            values = {'student': line.student_id.name, 'class': line.section_id.display_name or '',
                      'date': fields.Date.to_string(line.date), 'subject': line.subject_id.name or '',
                      'school': company.name}
            for key, value in values.items():
                text = text.replace('{%s}' % key, value or '')
            Message._queue(line.guardian_id.phone, text, partner=line.guardian_id.partner_id,
                           student=line.student_id, origin=self.env._('Absent alert'))
        return res
