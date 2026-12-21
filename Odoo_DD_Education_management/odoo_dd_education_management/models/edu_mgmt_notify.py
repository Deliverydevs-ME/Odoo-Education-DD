import json
import logging
import re
from urllib.parse import quote

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)
TIMEOUT = 20


def normalize_pk_mobile(number, country_code='92'):
    """Return digits-only international format: 0300-1234567 / +92 300 1234567 -> 923001234567."""
    if not number:
        return False
    digits = re.sub(r'\D', '', number)
    if digits.startswith('00'):
        digits = digits[2:]
    if digits.startswith('0') and len(digits) == 11:
        digits = country_code + digits[1:]
    elif len(digits) == 10 and digits.startswith('3'):
        digits = country_code + digits
    return digits if 10 <= len(digits) <= 15 else False


class EduMgmtSmsGateway(models.Model):
    _name = 'edu.mgmt.sms.gateway'
    _description = 'SMS / WhatsApp Gateway'
    _order = 'sequence, id'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    provider = fields.Selection([
        ('http', 'Generic HTTP API (local SMS providers)'),
        ('twilio', 'Twilio (SMS / WhatsApp)'),
        ('whatsapp_cloud', 'WhatsApp Cloud API (Meta)'),
    ], required=True, default='http')
    channel = fields.Selection([('sms', 'SMS'), ('whatsapp', 'WhatsApp')], default='sms', required=True)
    active = fields.Boolean(default=True)
    country_code = fields.Char(default='92')
    sender_id = fields.Char(string='Sender ID / Mask', help='Branded sender name or number.')
    # generic HTTP
    http_url = fields.Char(
        string='API URL',
        help='Placeholders: {to} {message} {sender} {api_key}. Example:\n'
             'https://api.provider.pk/send?key={api_key}&to={to}&mask={sender}&msg={message}')
    http_method = fields.Selection([('get', 'GET'), ('post_form', 'POST (form)'), ('post_json', 'POST (JSON)')],
                                   default='get')
    http_body = fields.Text(string='POST Body Template',
                            help='JSON or key=value lines with the same placeholders, used for POST methods.')
    api_key = fields.Char(string='API Key / Password', groups='base.group_system')
    success_keyword = fields.Char(help='Text that must appear in the response for success (optional).')
    # Twilio
    twilio_account_sid = fields.Char(string='Account SID', groups='base.group_system')
    twilio_auth_token = fields.Char(string='Auth Token', groups='base.group_system')
    twilio_from = fields.Char(string='From Number', help='+1415... or the WhatsApp-enabled number')
    # WhatsApp Cloud
    wa_phone_number_id = fields.Char(string='Phone Number ID')
    wa_access_token = fields.Char(string='Access Token', groups='base.group_system')
    wa_template = fields.Char(string='Template Name',
                              help='Approved template with one body parameter, required for business-initiated '
                                   'messages. Leave empty to send free text (only within the 24h window).')
    wa_language = fields.Char(string='Template Language', default='en')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    def _send(self, number, body):
        """Send one message. Returns (success, provider_response_text)."""
        self.ensure_one()
        gateway = self.sudo()
        if gateway.provider == 'http':
            return gateway._send_http(number, body)
        if gateway.provider == 'twilio':
            return gateway._send_twilio(number, body)
        return gateway._send_whatsapp_cloud(number, body)

    def _fill(self, template, number, body, encode):
        values = {'to': number, 'message': body, 'sender': self.sender_id or '', 'api_key': self.api_key or ''}
        if encode:
            values = {k: quote(str(v), safe='') for k, v in values.items()}
        return re.sub(r'\{(to|message|sender|api_key)\}', lambda m: values[m.group(1)], template or '')

    def _check_success(self, response):
        ok = 200 <= response.status_code < 300
        if ok and self.success_keyword:
            ok = self.success_keyword.lower() in response.text.lower()
        return ok, response.text[:500]

    def _send_http(self, number, body):
        if not self.http_url:
            raise UserError(self.env._('Configure the API URL of gateway %s.', self.name))
        if self.http_method == 'get':
            response = requests.get(self._fill(self.http_url, number, body, encode=True), timeout=TIMEOUT)
        elif self.http_method == 'post_json':
            payload = json.loads(self._fill(self.http_body, json.dumps(number)[1:-1], json.dumps(body)[1:-1],
                                            encode=False) or '{}')
            response = requests.post(self._fill(self.http_url, number, body, encode=True), json=payload,
                                     timeout=TIMEOUT)
        else:
            data = {}
            for line in (self.http_body or '').splitlines():
                if '=' in line:
                    key, value = line.split('=', 1)
                    data[key.strip()] = self._fill(value.strip(), number, body, encode=False)
            response = requests.post(self._fill(self.http_url, number, body, encode=True), data=data,
                                     timeout=TIMEOUT)
        return self._check_success(response)

    def _send_twilio(self, number, body):
        prefix = 'whatsapp:' if self.channel == 'whatsapp' else ''
        from_number = self.twilio_from or ''
        if prefix and not from_number.startswith(prefix):
            from_number = prefix + from_number
        response = requests.post(
            f'https://api.twilio.com/2010-04-01/Accounts/{self.twilio_account_sid}/Messages.json',
            data={'To': f'{prefix}+{number}', 'From': from_number, 'Body': body},
            auth=(self.twilio_account_sid or '', self.twilio_auth_token or ''), timeout=TIMEOUT)
        return self._check_success(response)

    def _send_whatsapp_cloud(self, number, body):
        if self.wa_template:
            message = {'type': 'template', 'template': {
                'name': self.wa_template, 'language': {'code': self.wa_language or 'en'},
                'components': [{'type': 'body', 'parameters': [{'type': 'text', 'text': body}]}]}}
        else:
            message = {'type': 'text', 'text': {'body': body}}
        response = requests.post(
            f'https://graph.facebook.com/v20.0/{self.wa_phone_number_id}/messages',
            headers={'Authorization': f'Bearer {self.wa_access_token}'},
            json=dict(messaging_product='whatsapp', to=number, **message), timeout=TIMEOUT)
        return self._check_success(response)

    def action_test(self):
        self.ensure_one()
        number = normalize_pk_mobile(self.env.user.partner_id.phone, self.country_code)
        if not number:
            raise UserError(self.env._('Set a mobile number on your user to send a test message.'))
        ok, text = self._send(number, self.env._('Education Management test message.'))
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': self.env._('Sent') if ok else self.env._('Failed'), 'message': text,
                       'type': 'success' if ok else 'danger', 'sticky': not ok},
        }


class EduMgmtSmsMessage(models.Model):
    _name = 'edu.mgmt.sms.message'
    _description = 'SMS / WhatsApp Message'
    _order = 'id desc'

    number = fields.Char(required=True)
    body = fields.Text(required=True)
    partner_id = fields.Many2one('res.partner', string='Recipient')
    student_id = fields.Many2one('edu.mgmt.student', index=True)
    gateway_id = fields.Many2one('edu.mgmt.sms.gateway')
    origin = fields.Char(help='What triggered the message, e.g. Absent alert, Fee reminder, Bulk message')
    state = fields.Selection([('queued', 'Queued'), ('sent', 'Sent'), ('failed', 'Failed'), ('cancelled', 'Cancelled')],
                             default='queued', required=True, index=True)
    attempts = fields.Integer(readonly=True)
    response = fields.Text(readonly=True)
    sent_on = fields.Datetime(readonly=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    @api.model
    def _default_gateway(self):
        return self.env['edu.mgmt.sms.gateway'].sudo().search(
            [('company_id', 'in', (False, self.env.company.id))], limit=1)

    @api.model
    def _queue(self, phone, body, partner=None, student=None, origin=None):
        """Queue a message; returns the record or an empty recordset when the number is invalid."""
        gateway = self._default_gateway()
        number = normalize_pk_mobile(phone, gateway.country_code or '92')
        if not number or not body:
            return self.browse()
        return self.sudo().create({
            'number': number, 'body': body, 'gateway_id': gateway.id,
            'partner_id': partner.id if partner else False,
            'student_id': student.id if student else False, 'origin': origin,
        })

    def action_send(self):
        for message in self.filtered(lambda m: m.state in ('queued', 'failed')):
            gateway = message.gateway_id or self._default_gateway()
            if not gateway:
                message.write({'state': 'failed', 'response': self.env._('No gateway configured.')})
                continue
            try:
                ok, text = gateway._send(message.number, message.body)
            except Exception as error:  # network errors must not block the queue
                _logger.warning('Education Management SMS to %s failed: %s', message.number, error)
                ok, text = False, str(error)
            message.write({
                'state': 'sent' if ok else 'failed', 'response': text, 'attempts': message.attempts + 1,
                'sent_on': fields.Datetime.now() if ok else False, 'gateway_id': gateway.id,
            })
        return True

    def action_cancel(self):
        self.filtered(lambda m: m.state in ('queued', 'failed')).write({'state': 'cancelled'})

    @api.model
    def _cron_send_queue(self, limit=200):
        if not self._default_gateway():
            # nothing configured yet: keep messages queued instead of marking them failed
            return
        messages = self.search([('state', '=', 'queued')], limit=limit, order='id')
        messages |= self.search([('state', '=', 'failed'), ('attempts', '<', 3)], limit=limit, order='id')
        messages.action_send()


class EduMgmtSmsComposer(models.TransientModel):
    _name = 'edu.mgmt.sms.composer'
    _description = 'Send SMS / WhatsApp to Students or Parents'

    target = fields.Selection([('sections', 'Sections'), ('students', 'Selected Students'), ('all', 'All Active Students')],
                              default='sections', required=True)
    section_ids = fields.Many2many('edu.mgmt.section', string='Sections')
    student_ids = fields.Many2many('edu.mgmt.student', string='Students')
    recipient = fields.Selection([('guardian', 'Parents / Guardians'), ('student', 'Students'), ('both', 'Both')],
                                 default='guardian', required=True)
    body = fields.Text(string='Message', required=True,
                       help='Placeholders: {student} {father} {class} {roll_no} {registration_no}')
    send_now = fields.Boolean(default=True)
    recipient_count = fields.Integer(compute='_compute_recipient_count')

    def _students(self):
        self.ensure_one()
        if self.target == 'students':
            return self.student_ids
        domain = [('state', '=', 'active')]
        if self.target == 'sections':
            domain.append(('section_id', 'in', self.section_ids.ids))
        return self.env['edu.mgmt.student'].search(domain)

    @api.depends('target', 'section_ids', 'student_ids', 'recipient')
    def _compute_recipient_count(self):
        for wizard in self:
            count = 0
            for student in wizard._students():
                if wizard.recipient in ('guardian', 'both') and student.primary_guardian_id.phone:
                    count += 1
                if wizard.recipient in ('student', 'both') and student.phone:
                    count += 1
            wizard.recipient_count = count

    def _render(self, student):
        values = {
            'student': student.name or '', 'father': student.father_name or '',
            'class': student.section_id.display_name or '', 'roll_no': student.roll_no or '',
            'registration_no': student.registration_no or '',
        }
        return re.sub(r'\{(student|father|class|roll_no|registration_no)\}', lambda m: values[m.group(1)], self.body)

    def action_send(self):
        self.ensure_one()
        Message = self.env['edu.mgmt.sms.message']
        messages = Message.browse()
        for student in self._students():
            body = self._render(student)
            if self.recipient in ('guardian', 'both'):
                guardian = student.primary_guardian_id
                messages |= Message._queue(guardian.phone, body, partner=guardian.partner_id, student=student,
                                           origin=self.env._('Bulk message'))
            if self.recipient in ('student', 'both'):
                messages |= Message._queue(student.phone, body, partner=student.partner_id, student=student,
                                           origin=self.env._('Bulk message'))
        if self.send_now:
            messages.action_send()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Messages'), 'res_model': 'edu.mgmt.sms.message',
            'view_mode': 'list,form', 'domain': [('id', 'in', messages.ids)],
        }
