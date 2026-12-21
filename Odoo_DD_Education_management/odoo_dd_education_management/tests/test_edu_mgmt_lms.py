from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


class EduMgmtLmsCommon(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.section_9a.capacity = 10
        cls.father.email = 'aslam.father@example.com'
        cls.ali = cls._create_student('Ali Aslam', email='ali.lms@example.com')
        cls.sara = cls._create_student('Sara Aslam', gender='female', cnic=False)
        cls.e_ali = cls._enroll(cls.ali, cls.section_9a)
        cls.e_sara = cls._enroll(cls.sara, cls.section_9a)
        cls.e_ali.elective_subject_ids = cls.bio
        cls.e_sara.elective_subject_ids = cls.cs
        cls.teacher = cls.env['hr.employee'].create({'name': 'T LMS Teacher', 'edu_mgmt_is_teacher': True})

    @classmethod
    def _assignment(cls, **kw):
        vals = {
            'name': 'T Chapter 1 Exercise', 'section_ids': [(6, 0, cls.section_9a.ids)],
            'subject_id': cls.math.id, 'teacher_id': cls.teacher.id, 'max_marks': 10,
            'deadline': fields.Datetime.now() + timedelta(days=2),
        }
        vals.update(kw)
        return cls.env['edu.mgmt.assignment'].create(vals)


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtLms(EduMgmtLmsCommon):

    def _members(self, channel):
        # the course responsible (current user) joins automatically: only look at students and guests
        return channel.sudo().channel_partner_ids.partner_id - self.env.user.partner_id

    def test_course_sync(self):
        course = self.env['slide.channel'].create({
            'name': 'T Mathematics 9', 'edu_mgmt_section_ids': [(6, 0, self.section_9a.ids)],
            'edu_mgmt_subject_id': self.math.id})
        self.assertEqual(self._members(course), self.ali.partner_id | self.sara.partner_id)
        self.assertEqual(course.edu_mgmt_student_count, 2)
        bio = self.env['slide.channel'].create({
            'name': 'T Biology 9', 'edu_mgmt_section_ids': [(6, 0, self.section_9a.ids)],
            'edu_mgmt_subject_id': self.bio.id})
        self.assertEqual(self._members(bio), self.ali.partner_id, 'only students who chose Biology')
        # a manually added guest is kept
        guest = self.env['res.partner'].create({'name': 'T Guest'})
        course.sudo()._action_add_members(guest)
        # new admission joins automatically, leaving removes
        bilal = self._create_student('Bilal Khan', cnic=False, guardian_link_ids=[])
        e_bilal = self._enroll(bilal, self.section_9a)
        self.assertIn(bilal.partner_id, self._members(course))
        e_bilal.write({'state': 'left'})
        self.assertNotIn(bilal.partner_id, self._members(course))
        self.assertIn(guest, self._members(course))
        # changing an elective moves the student between courses
        self.e_sara.elective_subject_ids = self.bio
        self.assertIn(self.sara.partner_id, self._members(bio))
        self.assertEqual(self.ali.edu_mgmt_course_count, 2)

    def test_assignment_workflow(self):
        assignment = self._assignment()
        assignment.action_publish()
        self.assertEqual(assignment.submission_ids.student_id, self.ali | self.sara)
        sub = assignment.submission_ids.filtered(lambda s: s.student_id == self.ali)
        self.assertTrue(sub._can_submit())
        sub._submit(answer='<p>x = 4</p>')
        self.assertEqual(sub.state, 'submitted')
        self.assertFalse(sub.is_late)
        with self.assertRaises(ValidationError):
            sub.marks = 11
        sub.write({'marks': 8, 'feedback': 'Good'})
        sub.action_grade()
        self.assertEqual(assignment.graded_count, 1)
        self.assertEqual(assignment.average_marks, 8)
        self.assertEqual(self.ali.edu_mgmt_pending_assignments, 0)
        self.assertEqual(self.sara.edu_mgmt_pending_assignments, 1)
        with self.assertRaises(UserError):
            assignment.action_draft()
        assignment.action_close()
        sara_sub = assignment.submission_ids.filtered(lambda s: s.student_id == self.sara)
        self.assertEqual(sara_sub.state, 'missing')
        self.assertFalse(sara_sub._can_submit())

    def test_late_and_elective_assignment(self):
        assignment = self._assignment(subject_id=self.bio.id,
                                      deadline=fields.Datetime.now() - timedelta(hours=1))
        assignment.action_publish()
        self.assertEqual(assignment.submission_ids.student_id, self.ali)
        assignment.submission_ids._submit(answer='<p>late</p>')
        self.assertTrue(assignment.submission_ids.is_late)
        strict = self._assignment(name='T Strict', allow_late=False,
                                  deadline=fields.Datetime.now() - timedelta(hours=1))
        strict.action_publish()
        with self.assertRaises(UserError):
            strict.submission_ids[0]._submit(answer='<p>too late</p>')

    def test_live_class(self):
        live = self.env['edu.mgmt.live.class'].create({
            'name': 'T Revision', 'section_ids': [(6, 0, self.section_9a.ids)], 'subject_id': self.math.id,
            'start': fields.Datetime.now() + timedelta(hours=1), 'duration': 1.5,
            'meeting_url': 'https://meet.google.com/abc-defg-hij'})
        self.assertEqual(live.stop, live.start + timedelta(hours=1, minutes=30))
        self.assertTrue(live._is_upcoming())
        self.assertEqual(live.action_join()['url'], 'https://meet.google.com/abc-defg-hij')

    def test_portal_access_wizard(self):
        wizard = self.env['edu.mgmt.portal.access.wizard'].create({
            'student_ids': [(6, 0, (self.ali | self.sara).ids)], 'include_guardians': True})
        wizard.action_grant()
        self.assertEqual(len(wizard.line_ids), 3, 'two students + one shared father')
        ali_line = wizard.line_ids.filtered(lambda l: l.partner_id == self.ali.partner_id)
        self.assertEqual(ali_line.login, self.ali.registration_no)
        self.assertEqual(len(ali_line.password), 8)
        father_line = wizard.line_ids.filtered(lambda l: l.role == 'parent')
        self.assertEqual(father_line.login, '3520299999991')
        self.assertTrue(self.ali.edu_mgmt_user_id.has_group('base.group_portal'))
        self.assertEqual(self.father.partner_id.user_ids._edu_mgmt_portal_students(), self.ali | self.sara)
        # running again re-uses users
        again = self.env['edu.mgmt.portal.access.wizard'].create({'student_ids': [(6, 0, self.ali.ids)]})
        again.action_grant()
        self.assertEqual(self.env['res.users'].search_count([('partner_id', '=', self.ali.partner_id.id)]), 1)
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_lms.action_report_portal_credentials', wizard.ids)
        self.assertIn(self.ali.registration_no.encode(), html)

    def test_certificate(self):
        course = self.env['slide.channel'].create({
            'name': 'T Certified Course', 'edu_mgmt_section_ids': [(6, 0, self.section_9a.ids)]})
        member = course.sudo().channel_partner_ids.filtered(lambda m: m.partner_id == self.ali.partner_id)
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_lms.action_report_course_certificate', member.ids)
        self.assertIn(b'Certificate of Completion', html)
        self.assertIn(b'Ali Aslam', html)
