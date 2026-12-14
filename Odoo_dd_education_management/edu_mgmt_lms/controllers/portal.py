from markupsafe import escape

from odoo import fields, http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.http.stream import content_disposition

from odoo.addons.portal.controllers.portal import CustomerPortal

MAX_UPLOAD_MB = 20


class EduMgmtLmsPortal(CustomerPortal):

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _edu_mgmt_students(self):
        return request.env.user._edu_mgmt_portal_students()

    def _edu_mgmt_submissions(self, students=None):
        students = students if students is not None else self._edu_mgmt_students()
        return request.env['edu.mgmt.assignment.submission'].sudo().search([
            ('student_id', 'in', students.ids), ('assignment_id.state', 'in', ('published', 'closed'))],
            order='deadline desc')

    def _edu_mgmt_live_classes(self, students=None, upcoming_only=False):
        students = students if students is not None else self._edu_mgmt_students()
        sections = students.section_id
        domain = [('section_ids', 'in', sections.ids), ('state', '!=', 'cancelled')]
        if upcoming_only:
            domain.append(('stop', '>=', fields.Datetime.now()))
        return request.env['edu.mgmt.live.class'].sudo().search(domain, order='start')

    def _edu_mgmt_get_submission(self, submission_id):
        submission = request.env['edu.mgmt.assignment.submission'].sudo().browse(submission_id).exists()
        if not submission or submission.student_id not in self._edu_mgmt_students():
            raise AccessError(request.env._('You cannot access this assignment.'))
        return submission

    def _prepare_portal_counter_values(self, counter):
        if counter == 'edu_mgmt_assignment_count':
            return 'edu.mgmt.assignment.submission', [
                ('student_id', 'in', self._edu_mgmt_students().ids),
                ('assignment_id.state', '=', 'published'),
                ('state', 'in', ('pending', 'returned')),
            ], 'sudo'
        if counter == 'edu_mgmt_live_class_count':
            return 'edu.mgmt.live.class', [
                ('section_ids', 'in', self._edu_mgmt_students().section_id.ids),
                ('state', '!=', 'cancelled'),
                ('stop', '>=', fields.Datetime.now()),
            ], 'sudo'
        return super()._prepare_portal_counter_values(counter)

    # ------------------------------------------------------------------
    # routes
    # ------------------------------------------------------------------
    @http.route('/my/learning', type='http', auth='user', website=True)
    def edu_mgmt_learning(self, **kw):
        students = self._edu_mgmt_students()
        members = request.env['slide.channel.partner'].sudo().search([
            ('partner_id', 'in', students.partner_id.ids), ('member_status', '!=', 'invited')])
        submissions = self._edu_mgmt_submissions(students)
        values = {
            'page_name': 'edu_mgmt_learning',
            'students': students,
            'members': members,
            'pending': submissions.filtered(lambda s: s.state in ('pending', 'returned')
                                            and s.assignment_id.state == 'published'),
            'graded': submissions.filtered(lambda s: s.state == 'graded')[:5],
            'live_classes': self._edu_mgmt_live_classes(students, upcoming_only=True)[:5],
            'now': fields.Datetime.now(),
        }
        return request.render('edu_mgmt_lms.portal_my_learning', values)

    @http.route('/my/assignments', type='http', auth='user', website=True)
    def edu_mgmt_assignments(self, filterby='all', **kw):
        submissions = self._edu_mgmt_submissions()
        filters = {
            'all': request.env._('All'),
            'pending': request.env._('To Do'),
            'submitted': request.env._('Submitted'),
            'graded': request.env._('Graded'),
        }
        if filterby == 'pending':
            submissions = submissions.filtered(lambda s: s.state in ('pending', 'returned'))
        elif filterby in ('submitted', 'graded'):
            submissions = submissions.filtered(lambda s: s.state == filterby)
        return request.render('edu_mgmt_lms.portal_my_assignments', {
            'page_name': 'edu_mgmt_assignments',
            'submissions': submissions,
            'filters': filters,
            'filterby': filterby if filterby in filters else 'all',
            'now': fields.Datetime.now(),
        })

    @http.route('/my/assignments/<int:submission_id>', type='http', auth='user', website=True)
    def edu_mgmt_assignment_detail(self, submission_id, **kw):
        submission = self._edu_mgmt_get_submission(submission_id)
        is_own = submission.student_id.partner_id == request.env.user.partner_id
        return request.render('edu_mgmt_lms.portal_assignment_detail', {
            'page_name': 'edu_mgmt_assignment',
            'submission': submission,
            'assignment': submission.assignment_id,
            'can_submit': is_own and submission._can_submit(),
            'message': kw.get('message'),
            'error': kw.get('error'),
            'now': fields.Datetime.now(),
        })

    @http.route('/my/assignments/<int:submission_id>/submit', type='http', auth='user', website=True,
                methods=['POST'])
    def edu_mgmt_assignment_submit(self, submission_id, answer='', **kw):
        submission = self._edu_mgmt_get_submission(submission_id)
        if submission.student_id.partner_id != request.env.user.partner_id:
            raise AccessError(request.env._('Only the student can submit the assignment.'))
        files = [f for f in request.httprequest.files.getlist('attachments') if f and f.filename]
        attachments = request.env['ir.attachment'].sudo()
        for upload in files:
            data = upload.read()
            if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
                return request.redirect(f'/my/assignments/{submission.id}?error=size')
            attachments |= attachments.create({
                'name': upload.filename,
                'raw': data,
                'res_model': 'edu.mgmt.assignment.submission',
                'res_id': submission.id,
                'mimetype': upload.mimetype,
            })
        text = (answer or '').strip()
        if not text and not attachments and not submission.attachment_ids:
            return request.redirect(f'/my/assignments/{submission.id}?error=empty')
        try:
            submission._submit(
                answer=('<p>%s</p>' % escape(text).replace('\n', '<br/>')) if text else None,
                attachments=attachments)
        except UserError:
            return request.redirect(f'/my/assignments/{submission.id}?error=closed')
        return request.redirect(f'/my/assignments/{submission.id}?message=submitted')

    @http.route('/my/assignments/<int:submission_id>/file/<int:attachment_id>', type='http', auth='user')
    def edu_mgmt_assignment_file(self, submission_id, attachment_id, **kw):
        submission = self._edu_mgmt_get_submission(submission_id)
        allowed = submission.attachment_ids | submission.assignment_id.attachment_ids
        attachment = allowed.filtered(lambda a: a.id == attachment_id)
        if not attachment:
            raise AccessError(request.env._('You cannot access this file.'))
        return request.make_response(
            attachment.raw.content if attachment.raw else b'',
            headers=[('Content-Type', attachment.mimetype or 'application/octet-stream'),
                     ('Content-Disposition', content_disposition(attachment.name))])

    @http.route('/my/live-classes', type='http', auth='user', website=True)
    def edu_mgmt_live_classes(self, **kw):
        classes = self._edu_mgmt_live_classes()
        now = fields.Datetime.now()
        return request.render('edu_mgmt_lms.portal_my_live_classes', {
            'page_name': 'edu_mgmt_live_classes',
            'upcoming': classes.filtered(lambda c: c.stop >= now and c.state == 'scheduled'),
            'past': classes.filtered(lambda c: c.stop < now or c.state == 'done').sorted('start', reverse=True),
            'now': now,
        })
