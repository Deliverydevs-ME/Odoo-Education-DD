import secrets
import string

from odoo import fields, models
from odoo.exceptions import UserError

ALPHABET = string.ascii_letters.replace('l', '').replace('I', '').replace('O', '') + '23456789'


def _random_password(length=8):
    return ''.join(secrets.choice(ALPHABET) for _i in range(length))


class EduMgmtPortalAccessWizard(models.TransientModel):
    _name = 'edu.mgmt.portal.access.wizard'
    _description = 'Grant Student / Parent Portal Access'

    student_ids = fields.Many2many('edu.mgmt.student', string='Students', required=True)
    include_guardians = fields.Boolean(string='Also create parent (primary guardian) logins', default=True)
    login_mode = fields.Selection([
        ('registration', 'Registration No. (students) / CNIC (parents)'),
        ('email', 'E-mail (fall back to registration no. / CNIC)'),
    ], default='registration', required=True)
    line_ids = fields.One2many('edu.mgmt.portal.access.wizard.line', 'wizard_id', string='Credentials', readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('done', 'Done')], default='draft')

    def _login_for(self, partner, fallback):
        if self.login_mode == 'email' and partner.email:
            return partner.email.strip().lower()
        return fallback

    def _ensure_user(self, partner, login):
        Users = self.env['res.users'].sudo().with_context(no_reset_password=True)
        user = Users.with_context(active_test=False).search([('partner_id', '=', partner.id)], limit=1)
        if user:
            if not user.active:
                user.active = True
            return user, False
        if Users.with_context(active_test=False).search_count([('login', '=', login)]):
            raise UserError(self.env._('The login "%s" is already used by another user.', login))
        password = _random_password()
        user = Users.create({
            'partner_id': partner.id,
            'login': login,
            'password': password,
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])],
        })
        return user, password

    def action_grant(self):
        self.ensure_one()
        lines = []
        done_partners = set()
        for student in self.student_ids:
            if not student.registration_no or student.registration_no == 'New':
                raise UserError(self.env._('%s has no registration number.', student.name))
            people = [(student.partner_id, student.registration_no, 'student')]
            guardian = student.primary_guardian_id
            if self.include_guardians and guardian:
                fallback = (guardian.cnic or '').replace('-', '') or f'P-{student.registration_no}'
                people.append((guardian.partner_id, fallback, 'parent'))
            for partner, fallback, role in people:
                if partner.id in done_partners:
                    continue
                done_partners.add(partner.id)
                user, password = self._ensure_user(partner, self._login_for(partner, fallback))
                lines.append((0, 0, {
                    'student_id': student.id, 'partner_id': partner.id, 'role': role,
                    'login': user.login, 'password': password or self.env._('(existing user)'),
                }))
        self.write({'line_ids': lines, 'state': 'done'})
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_print(self):
        return self.env.ref('edu_mgmt_lms.action_report_portal_credentials').report_action(self)


class EduMgmtPortalAccessWizardLine(models.TransientModel):
    _name = 'edu.mgmt.portal.access.wizard.line'
    _description = 'Portal Credential'

    wizard_id = fields.Many2one('edu.mgmt.portal.access.wizard', required=True, ondelete='cascade')
    student_id = fields.Many2one('edu.mgmt.student')
    partner_id = fields.Many2one('res.partner', string='Name')
    role = fields.Selection([('student', 'Student'), ('parent', 'Parent')])
    login = fields.Char()
    password = fields.Char(help='Shown once. Ask users to change it after the first login.')
