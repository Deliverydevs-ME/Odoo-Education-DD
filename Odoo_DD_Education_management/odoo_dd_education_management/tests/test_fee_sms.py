from unittest.mock import MagicMock, patch

from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon
from odoo.addons.odoo_dd_education_management.tests.common_fees import ensure_accounting


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestFeeSms(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_accounting(cls.env)

    def test_fee_reminder(self):
        env = self.env
        env['edu.mgmt.sms.gateway'].search([]).write({'active': False})
        env['edu.mgmt.sms.gateway'].create({'name': 'T GW', 'provider': 'http',
                                          'http_url': 'https://sms.example.pk/?to={to}&m={message}'})
        tuition = env.ref('edu_mgmt_fees.fee_head_tuition')
        env['edu.mgmt.fee.structure'].create({
            'name': 'T Monthly', 'academic_year_id': self.year.id, 'class_ids': [(6, 0, self.class_9.ids)],
            'line_ids': [(0, 0, {'head_id': tuition.id, 'amount': 7500})]})
        ali = self._create_student('Ali Aslam')
        self._enroll(ali, self.section_9a)
        batch = env['edu.mgmt.fee.batch'].create({
            'name': 'T Apr', 'period_label': 'Apr-2040', 'academic_year_id': self.year.id,
            'issue_date': '2040-04-01', 'due_date': '2040-04-10', 'section_ids': [(6, 0, self.section_9a.ids)]})
        batch.action_generate()
        response = MagicMock(status_code=200, text='OK')
        with patch('odoo.addons.odoo_dd_education_management.models.edu_mgmt_notify.requests.get', return_value=response):
            batch.move_ids.action_edu_mgmt_sms_reminder()
        message = env['edu.mgmt.sms.message'].search([('student_id', '=', ali.id)])
        self.assertEqual(message.state, 'sent')
        self.assertIn('Rs. 7,500', message.body)
        self.assertIn('Apr-2040', message.body)
        self.assertIn(batch.move_ids.edu_mgmt_consumer_no, message.body)
