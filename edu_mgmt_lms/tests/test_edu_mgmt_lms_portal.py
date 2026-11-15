from datetime import timedelta

from odoo import fields
from odoo.http import Request
from odoo.tests import HttpCase, tagged

from .test_edu_mgmt_lms import EduMgmtLmsCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtLmsPortal(EduMgmtLmsCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.assignment = cls._assignment(description='<p>Solve Q1 to Q5</p>')
        cls.assignment.action_publish()
        cls.course = cls.env['slide.channel'].create({
            'name': 'T Portal Maths Course', 'edu_mgmt_section_ids': [(6, 0, cls.section_9a.ids)]})
        cls.live = cls.env['edu.mgmt.live.class'].create({
            'name': 'T Live Algebra', 'section_ids': [(6, 0, cls.section_9a.ids)], 'subject_id': cls.math.id,
            'start': fields.Datetime.now() + timedelta(days=1), 'meeting_url': 'https://zoom.us/j/123'})
        wizard = cls.env['edu.mgmt.portal.access.wizard'].create({
            'student_ids': [(6, 0, (cls.ali | cls.sara).ids)], 'include_guardians': True})
        wizard.action_grant()
        # fixed passwords for the HTTP login
        for line in wizard.line_ids:
            cls.env['res.users'].search([('partner_id', '=', line.partner_id.id)]).password = 'EduTest#2040'
        cls.ali_login = cls.ali.registration_no
        cls.father_login = '3520299999991'

    def _sub(self, student):
        return self.assignment.submission_ids.filtered(lambda s: s.student_id == student)

    def test_student_portal_and_upload(self):
        self.authenticate(self.ali_login, 'EduTest#2040')
        for url, needle in (('/my/learning', 'T Portal Maths Course'), ('/my/learning', 'T Chapter 1 Exercise'), ('/my/assignments', 'T Chapter 1 Exercise'),
                            ('/my/live-classes', 'T Live Algebra')):
            response = self.url_open(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertIn(needle, response.text, url)
        sub = self._sub(self.ali)
        page = self.url_open(f'/my/assignments/{sub.id}')
        self.assertIn('Solve Q1 to Q5', page.text)
        self.assertIn('name="attachments"', page.text)
        response = self.url_open(
            f'/my/assignments/{sub.id}/submit',
            data={'answer': 'My answers <script>x</script>', 'csrf_token': Request.csrf_token(self)},
            files={'attachments': ('homework.pdf', b'%PDF-1.4 test', 'application/pdf')})
        self.assertEqual(response.status_code, 200)
        self.assertIn('Your work has been submitted', response.text)
        sub.invalidate_recordset()
        self.assertEqual(sub.state, 'submitted')
        self.assertEqual(sub.attachment_ids.name, 'homework.pdf')
        self.assertNotIn('<script>', sub.answer)
        file_response = self.url_open(f'/my/assignments/{sub.id}/file/{sub.attachment_ids.id}')
        self.assertEqual(file_response.content, b'%PDF-1.4 test')

    def test_cannot_open_other_students_work(self):
        self.authenticate(self.ali_login, 'EduTest#2040')
        other = self._sub(self.sara)
        response = self.url_open(f'/my/assignments/{other.id}')
        self.assertEqual(response.status_code, 403)
        response = self.url_open(f'/my/assignments/{other.id}/submit',
                                 data={'answer': 'hack', 'csrf_token': Request.csrf_token(self)})
        self.assertEqual(response.status_code, 403)
        other.invalidate_recordset()
        self.assertEqual(other.state, 'pending')

    def test_parent_sees_children_but_cannot_submit(self):
        self.authenticate(self.father_login, 'EduTest#2040')
        response = self.url_open('/my/learning')
        self.assertIn('Ali Aslam', response.text)
        self.assertIn('Sara Aslam', response.text)
        sub = self._sub(self.sara)
        page = self.url_open(f'/my/assignments/{sub.id}')
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('name="attachments"', page.text)
        response = self.url_open(f'/my/assignments/{sub.id}/submit',
                                 data={'answer': 'parent', 'csrf_token': Request.csrf_token(self)})
        self.assertEqual(response.status_code, 403)
