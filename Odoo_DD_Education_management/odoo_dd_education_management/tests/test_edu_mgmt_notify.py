from unittest.mock import MagicMock, patch

from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon
from odoo.addons.odoo_dd_education_management.models.edu_mgmt_notify import normalize_pk_mobile

REQUESTS = 'odoo.addons.odoo_dd_education_management.models.edu_mgmt_notify.requests'


def _response(status=200, text='OK'):
    response = MagicMock()
    response.status_code = status
    response.text = text
    return response


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtNotify(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['edu.mgmt.sms.gateway'].search([]).write({'active': False})
        cls.gateway = cls.env['edu.mgmt.sms.gateway'].create({
            'name': 'T Local SMS', 'provider': 'http', 'sender_id': 'SCHOOL', 'api_key': 'k3y',
            'http_url': 'https://sms.example.pk/send?key={api_key}&to={to}&mask={sender}&msg={message}',
            'success_keyword': 'OK', 'sequence': 0})

    def test_normalize(self):
        for raw in ('0300-1234567', '+92 300 1234567', '923001234567', '00923001234567', '3001234567'):
            self.assertEqual(normalize_pk_mobile(raw), '923001234567', raw)
        self.assertFalse(normalize_pk_mobile('12345'))
        self.assertFalse(normalize_pk_mobile(False))

    def test_http_gateway_success_and_retry(self):
        message = self.env['edu.mgmt.sms.message']._queue('0300-1234567', 'Fee due: Rs 5,000 & thanks')
        self.assertEqual((message.number, message.gateway_id), ('923001234567', self.gateway))
        with patch(f'{REQUESTS}.get', return_value=_response(500, 'error')) as get:
            message.action_send()
        self.assertEqual((message.state, message.attempts), ('failed', 1))
        url = get.call_args.args[0]
        self.assertIn('to=923001234567', url)
        self.assertIn('msg=Fee%20due%3A%20Rs%205%2C000%20%26%20thanks', url)
        self.assertIn('mask=SCHOOL', url)
        with patch(f'{REQUESTS}.get', return_value=_response(200, 'Message OK id=7')):
            self.env['edu.mgmt.sms.message']._cron_send_queue()
        self.assertEqual((message.state, message.attempts), ('sent', 2))
        self.assertTrue(message.sent_on)
        self.assertFalse(self.env['edu.mgmt.sms.message']._queue('123', 'invalid number'))

    def test_network_error_does_not_crash(self):
        message = self.env['edu.mgmt.sms.message']._queue('03001234567', 'x')
        with patch(f'{REQUESTS}.get', side_effect=ConnectionError('timeout')):
            message.action_send()
        self.assertEqual(message.state, 'failed')
        self.assertIn('timeout', message.response)

    def test_twilio_and_whatsapp_cloud(self):
        twilio = self.env['edu.mgmt.sms.gateway'].create({
            'name': 'T Twilio', 'provider': 'twilio', 'channel': 'whatsapp', 'twilio_account_sid': 'AC1',
            'twilio_auth_token': 'tok', 'twilio_from': '+14155238886'})
        with patch(f'{REQUESTS}.post', return_value=_response(201, '{"sid": "SM1"}')) as post:
            ok, _text = twilio._send('923001234567', 'Hello')
        self.assertTrue(ok)
        self.assertEqual(post.call_args.kwargs['data']['To'], 'whatsapp:+923001234567')
        self.assertEqual(post.call_args.kwargs['data']['From'], 'whatsapp:+14155238886')
        meta = self.env['edu.mgmt.sms.gateway'].create({
            'name': 'T Meta', 'provider': 'whatsapp_cloud', 'wa_phone_number_id': '555', 'wa_access_token': 't',
            'wa_template': 'school_alert'})
        with patch(f'{REQUESTS}.post', return_value=_response(200, '{"messages": []}')) as post:
            ok, _text = meta._send('923001234567', 'Ali was absent')
        self.assertTrue(ok)
        payload = post.call_args.kwargs['json']
        self.assertEqual(payload['template']['name'], 'school_alert')
        self.assertEqual(payload['template']['components'][0]['parameters'][0]['text'], 'Ali was absent')
        self.assertIn('/555/messages', post.call_args.args[0])

    def test_bulk_composer(self):
        ali = self._create_student('Ali Aslam', phone='0321-7654321')
        self._enroll(ali, self.section_9a)
        composer = self.env['edu.mgmt.sms.composer'].create({
            'target': 'sections', 'section_ids': [(6, 0, self.section_9a.ids)], 'recipient': 'both',
            'body': 'Dear {father}, {student} (Roll {roll_no}) PTM on Saturday.', 'send_now': False})
        self.assertEqual(composer.recipient_count, 2)
        composer.action_send()
        messages = self.env['edu.mgmt.sms.message'].search([('student_id', '=', ali.id)])
        self.assertEqual(set(messages.mapped('number')), {'923001234567', '923217654321'})
        self.assertEqual(messages[0].body, 'Dear Muhammad Aslam, Ali Aslam (Roll 1) PTM on Saturday.')
        self.assertTrue(all(m.state == 'queued' for m in messages))

    def test_no_gateway_keeps_queue(self):
        message = self.env['edu.mgmt.sms.message']._queue('0300-1234567', 'hello')
        self.env['edu.mgmt.sms.gateway'].search([]).write({'active': False})
        with patch(f'{REQUESTS}.get') as get:
            self.env['edu.mgmt.sms.message']._cron_send_queue()
        get.assert_not_called()
        self.assertEqual((message.state, message.attempts), ('queued', 0))
