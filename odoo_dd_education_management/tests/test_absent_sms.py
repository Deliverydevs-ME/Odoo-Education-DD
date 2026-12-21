from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestAbsentSms(EduMgmtCommon):

    def test_absent_alert_queued(self):
        self.env.company.write({'edu_mgmt_absent_sms': True, 'edu_mgmt_notify_absent': True})
        ali = self._create_student('Ali Aslam')
        self._enroll(ali, self.section_9a)
        sheet = self.env['edu.mgmt.attendance.sheet'].create({'section_id': self.section_9a.id, 'date': '2040-04-02'})
        sheet.line_ids.status = 'absent'
        sheet.action_done()
        message = self.env['edu.mgmt.sms.message'].search([('student_id', '=', ali.id)])
        self.assertEqual(len(message), 1)
        self.assertEqual(message.number, '923001234567')
        self.assertIn('Ali Aslam', message.body)
        self.assertIn('2040-04-02', message.body)
        self.assertEqual(message.origin, 'Absent alert')
        # re-submitting does not send twice
        sheet.action_draft()
        sheet.action_done()
        self.assertEqual(self.env['edu.mgmt.sms.message'].search_count([('student_id', '=', ali.id)]), 1)
