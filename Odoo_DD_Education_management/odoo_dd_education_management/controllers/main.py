import base64
import re

from odoo import fields, http
from odoo.exceptions import UserError, ValidationError
from odoo.http import request
from odoo.http.stream import content_disposition

from odoo.addons.odoo_dd_education_management.models.utils import normalize_cnic

MAX_FILE_MB = 5
REQUIRED = ['applicant_name', 'father_name', 'gender', 'date_of_birth', 'cnic', 'father_cnic', 'father_phone']


class EduMgmtAdmissionWebsite(http.Controller):

    def _open_registers(self):
        today = fields.Date.context_today(request.env.user)
        return request.env['edu.mgmt.admission.register'].sudo().search([
            ('state', '=', 'open'), ('website_published', '=', True),
            ('date_start', '<=', today), ('date_end', '>=', today),
            ('company_id', '=', request.env.website.company_id.id),
        ])

    def _get_register(self, register_id):
        register = self._open_registers().filtered(lambda r: r.id == register_id)
        if not register:
            raise request.not_found()
        return register

    def _form_values(self, register, post=None, errors=None):
        env = request.env
        return {
            'register': register,
            'post': post or {},
            'errors': errors or {},
            'provinces': env['res.country.state'].sudo().search([('country_id.code', '=', 'PK')]),
            'boards': env['edu.mgmt.board'].sudo().search([]),
            'quotas': register.quota_ids.category_id,
        }

    @http.route('/admission', type='http', auth='public', website=True, sitemap=True)
    def admission_index(self, **kw):
        return request.render('edu_mgmt_admission_website.admission_index', {'registers': self._open_registers()})

    @http.route('/admission/apply/<int:register_id>', type='http', auth='public', website=True, sitemap=False)
    def admission_form(self, register_id, **kw):
        register = self._get_register(register_id)
        return request.render('edu_mgmt_admission_website.admission_form', self._form_values(register))

    def _validate(self, register, post):
        errors = {}
        for key in REQUIRED:
            if not (post.get(key) or '').strip():
                errors[key] = request.env._('Required')
        for key in ('cnic', 'father_cnic'):
            digits = re.sub(r'\D', '', post.get(key) or '')
            if post.get(key) and len(digits) != 13:
                errors[key] = request.env._('Enter 13 digits (12345-1234567-1)')
        phone = re.sub(r'\D', '', post.get('father_phone') or '')
        if post.get('father_phone') and not (10 <= len(phone) <= 13):
            errors['father_phone'] = request.env._('Enter a valid mobile number')
        if post.get('email') and '@' not in post['email']:
            errors['email'] = request.env._('Enter a valid e-mail')
        for prefix in ('ssc', 'hssc'):
            total, obtained = post.get(f'{prefix}_total'), post.get(f'{prefix}_obtained')
            if total or obtained:
                try:
                    if not 0 <= float(obtained or 0) <= float(total or 0):
                        errors[f'{prefix}_obtained'] = request.env._('Obtained marks cannot exceed total marks')
                except ValueError:
                    errors[f'{prefix}_obtained'] = request.env._('Enter numbers only')
        cnic = normalize_cnic(post.get('cnic'))
        if cnic and 'cnic' not in errors and request.env['edu.mgmt.admission.application'].sudo().search_count([
                ('register_id', '=', register.id), ('cnic', '=', cnic), ('state', 'not in', ('cancelled', 'rejected'))]):
            errors['cnic'] = request.env._('An application with this B-Form / CNIC already exists.')
        return errors

    def _qualification(self, level, post):
        prefix = 'ssc' if level == 'ssc' else 'hssc'
        if not post.get(f'{prefix}_total'):
            return None
        return (0, 0, {
            'level': level,
            'group': post.get(f'{prefix}_group'),
            'board_id': int(post[f'{prefix}_board_id']) if post.get(f'{prefix}_board_id') else False,
            'roll_no': post.get(f'{prefix}_roll_no'),
            'passing_year': int(post[f'{prefix}_year']) if (post.get(f'{prefix}_year') or '').isdigit() else 0,
            'total_marks': float(post[f'{prefix}_total']),
            'obtained_marks': float(post.get(f'{prefix}_obtained') or 0),
        })

    @http.route('/admission/apply/<int:register_id>/submit', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def admission_submit(self, register_id, **post):
        register = self._get_register(register_id)
        files = request.httprequest.files
        post = {k: v for k, v in post.items() if isinstance(v, str)}
        errors = self._validate(register, post)
        photo = files.get('photo')
        photo_data = photo.read() if photo and photo.filename else b''
        if len(photo_data) > MAX_FILE_MB * 1024 * 1024:
            errors['photo'] = request.env._('Photo must be smaller than %s MB', MAX_FILE_MB)
        if errors:
            return request.render('edu_mgmt_admission_website.admission_form', self._form_values(register, post, errors))

        quota = register.quota_ids.category_id.filtered(lambda c: str(c.id) == post.get('category_id'))
        qualifications = [q for q in (self._qualification('ssc', post), self._qualification('hssc', post)) if q]
        vals = {
            'register_id': register.id,
            'applicant_name': post['applicant_name'].strip(),
            'father_name': post['father_name'].strip(),
            'gender': post['gender'] if post['gender'] in ('male', 'female', 'other') else 'other',
            'date_of_birth': post['date_of_birth'],
            'cnic': post['cnic'],
            'father_cnic': post['father_cnic'],
            'father_phone': post['father_phone'],
            'father_occupation': post.get('father_occupation'),
            'phone': post.get('phone'),
            'email': post.get('email'),
            'street': post.get('street'),
            'city': post.get('city'),
            'state_id': int(post['state_id']) if post.get('state_id', '').isdigit() else False,
            'domicile_state_id': int(post['domicile_state_id']) if post.get('domicile_state_id', '').isdigit() else False,
            'domicile_district': post.get('domicile_district'),
            'religion': post.get('religion') or 'islam',
            'is_hafiz': bool(post.get('is_hafiz')),
            'is_disabled': bool(post.get('is_disabled')),
            'is_orphan': bool(post.get('is_orphan')),
            'previous_institution': post.get('previous_institution'),
            'category_id': quota.id or False,
            'qualification_ids': qualifications,
        }
        if photo_data:
            vals['image_1920'] = base64.b64encode(photo_data)
        Application = request.env['edu.mgmt.admission.application'].sudo()
        try:
            application = Application.create(vals)
            application.action_submit()
        except (UserError, ValidationError) as error:
            errors['form'] = str(error)
            request.env.cr.rollback()
            return request.render('edu_mgmt_admission_website.admission_form', self._form_values(register, post, errors))
        for upload in files.getlist('documents'):
            if not upload or not upload.filename:
                continue
            data = upload.read()
            if len(data) > MAX_FILE_MB * 1024 * 1024:
                continue
            request.env['ir.attachment'].sudo().create({
                'name': upload.filename, 'raw': data, 'mimetype': upload.mimetype,
                'res_model': application._name, 'res_id': application.id,
            })
        application.message_post(body=request.env._('Application submitted online from the website.'))
        return request.render('edu_mgmt_admission_website.admission_thanks', {'application': application})

    @http.route('/admission/status', type='http', auth='public', website=True, sitemap=True)
    def admission_status(self, application_no=None, cnic=None, **kw):
        application = None
        searched = bool(application_no and cnic)
        if searched:
            application = request.env['edu.mgmt.admission.application'].sudo().search([
                ('name', '=', application_no.strip()), ('cnic', '=', normalize_cnic(cnic))], limit=1)
        return request.render('edu_mgmt_admission_website.admission_status', {
            'application': application, 'searched': searched,
            'application_no': application_no or '', 'cnic': cnic or '',
        })

    @http.route('/admission/status/admit-card', type='http', auth='public', website=True, sitemap=False)
    def admission_admit_card(self, application_no=None, cnic=None, **kw):
        if not (application_no and cnic):
            raise request.not_found()
        application = request.env['edu.mgmt.admission.application'].sudo().search([
            ('name', '=', application_no.strip()), ('cnic', '=', normalize_cnic(cnic)),
            ('test_roll_no', '!=', False), ('state', 'in', ('verified', 'selected', 'waitlisted'))], limit=1)
        if not application:
            raise request.not_found()
        pdf, _ = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
            'edu_mgmt_admission.action_report_admit_card', application.ids)
        return request.make_response(pdf, headers=[
            ('Content-Type', 'application/pdf'),
            ('Content-Disposition', content_disposition(f'Admit Card {application.name}.pdf'))])
