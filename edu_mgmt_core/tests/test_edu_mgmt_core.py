from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtCore(EduMgmtCommon):

    def test_student_registration_and_cnic(self):
        student = self._create_student('Ali Aslam')
        self.assertTrue(student.registration_no.startswith('STU-'))
        self.assertEqual(student.cnic, '35202-1234567-3', 'CNIC must be normalized to NADRA format')
        self.assertEqual(self.father.cnic, '35202-9999999-1')
        self.assertEqual(student.primary_guardian_id, self.father)
        self.assertEqual(student.partner_id.ref, student.registration_no)
        with self.assertRaises(ValidationError):
            self._create_student('Bad Cnic', cnic='12345')

    def test_siblings(self):
        ali = self._create_student('Ali Aslam')
        sara = self._create_student('Sara Aslam', gender='female')
        self.assertEqual(ali.sibling_ids, sara)
        self.assertEqual(sara.sibling_count, 1)
        self.assertEqual(self.father.student_count, 2)

    def test_enrollment_roll_numbers_and_subjects(self):
        ali = self._create_student('Ali Aslam')
        sara = self._create_student('Sara Aslam', gender='female')
        e1 = self._enroll(ali, self.section_9a)
        e2 = self._enroll(sara, self.section_9a)
        self.assertEqual((e1.roll_no, e2.roll_no), ('1', '2'))
        self.assertEqual(ali.state, 'active')
        self.assertEqual(ali.section_id, self.section_9a)
        self.assertEqual(ali.class_id, self.class_9)
        self.assertEqual(ali.campus_id, self.campus)
        self.assertEqual(self.section_9a.student_count, 2)
        self.assertEqual(e1.available_elective_ids, self.bio | self.cs)
        e1.elective_subject_ids = self.cs
        self.assertEqual(e1.subject_ids, self.math | self.cs)

    def test_section_capacity(self):
        for i in range(3):
            self._enroll(self._create_student(f'Student {i}'), self.section_9a)
        with self.assertRaises(ValidationError):
            self._enroll(self._create_student('One Too Many'), self.section_9a)

    def test_promotion_and_detention(self):
        ali = self._create_student('Ali Aslam')
        sara = self._create_student('Sara Aslam', gender='female')
        e_ali = self._enroll(ali, self.section_9a)
        e_ali.elective_subject_ids = self.bio
        e_sara = self._enroll(sara, self.section_9a)
        wizard = self.env['edu.mgmt.promotion.wizard'].create({'section_id': self.section_9a.id})
        self.assertEqual(wizard.to_class_id, self.class_10)
        self.assertEqual(wizard.to_academic_year_id, self.next_year)
        wizard.line_ids.filtered(lambda l: l.student_id == sara).decision = 'repeat'
        wizard.action_confirm()
        self.assertEqual(e_ali.state, 'promoted')
        self.assertEqual(e_sara.state, 'repeated')
        self.assertEqual(ali.class_id, self.class_10)
        self.assertEqual(ali.academic_year_id, self.next_year)
        self.assertEqual(ali.current_enrollment_id.elective_subject_ids, self.bio)
        self.assertEqual(ali.current_enrollment_id.previous_enrollment_id, e_ali)
        self.assertEqual(sara.class_id, self.class_9)
        self.assertEqual(sara.academic_year_id, self.next_year)

    def test_graduation_from_final_class(self):
        section_10 = self.env['edu.mgmt.section'].create({
            'name': 'A', 'class_id': self.class_10.id, 'academic_year_id': self.year.id})
        ali = self._create_student('Ali Aslam')
        self._enroll(ali, section_10)
        wizard = self.env['edu.mgmt.promotion.wizard'].create({'section_id': section_10.id})
        self.assertFalse(wizard.to_class_id)
        wizard.action_confirm()
        self.assertEqual(ali.state, 'graduated')

    def test_leaving_certificate_and_reports(self):
        ali = self._create_student('Ali Aslam')
        self._enroll(ali, self.section_9a)
        id_card, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_core.action_report_student_id_card', ali.ids)
        self.assertIn(b'Ali Aslam', id_card)
        wizard = self.env['edu.mgmt.leaving.wizard'].create({
            'student_ids': [(6, 0, ali.ids)], 'reason': 'transfer', 'conduct': 'very_good'})
        wizard.action_confirm()
        self.assertEqual(ali.state, 'left')
        self.assertTrue(ali.leaving_certificate_no.startswith('SLC-'))
        self.assertEqual(ali.enrollment_ids.state, 'left')
        for report in ('edu_mgmt_core.action_report_leaving_certificate',
                       'edu_mgmt_core.action_report_character_certificate'):
            html, _ = self.env['ir.actions.report']._render_qweb_html(report, ali.ids)
            self.assertIn(b'Muhammad Aslam', html)
