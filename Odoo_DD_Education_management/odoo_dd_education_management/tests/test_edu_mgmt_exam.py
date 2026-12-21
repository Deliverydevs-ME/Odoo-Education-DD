from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtExam(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.ali = cls._create_student('Ali Aslam')
        cls.sara = cls._create_student('Sara Aslam', gender='female', cnic=False)
        cls.bilal = cls._create_student('Bilal Khan', cnic=False, guardian_link_ids=[])
        cls.e_ali = cls._enroll(cls.ali, cls.section_9a)
        cls.e_sara = cls._enroll(cls.sara, cls.section_9a)
        cls.e_bilal = cls._enroll(cls.bilal, cls.section_9a)
        cls.e_ali.elective_subject_ids = cls.bio
        cls.e_sara.elective_subject_ids = cls.cs
        cls.e_bilal.elective_subject_ids = cls.bio
        cls.exam = env['edu.mgmt.exam'].create({
            'name': 'T Mid Term', 'code': 'TMT', 'exam_type_id': env.ref('edu_mgmt_exam.exam_type_mid').id,
            'academic_year_id': cls.year.id, 'section_ids': [(6, 0, cls.section_9a.ids)],
            'grading_scale_id': env.ref('edu_mgmt_exam.grading_bise').id, 'date_start': '2040-09-01'})

    def _set(self, exam, student, subject, theory, practical=0.0, absent=False):
        mark = exam.result_ids.mark_ids.filtered(lambda m: m.student_id == student and m.subject_id == subject)
        mark.write({'theory_marks': theory, 'practical_marks': practical, 'is_absent': absent})
        return mark

    def _result(self, exam, student):
        return exam.result_ids.filtered(lambda r: r.student_id == student)

    def test_bise_flow(self):
        exam = self.exam
        exam.action_generate_papers()
        self.assertEqual(exam.paper_ids.subject_id, self.math | self.bio | self.cs)
        self.assertEqual(exam.paper_ids[0].pass_marks, 33.0)
        exam.action_schedule()
        exam.action_start_marks()
        self.assertEqual(exam.state, 'marks')
        self.assertEqual(len(exam.result_ids), 3)
        self.assertEqual(self._result(exam, self.ali).mark_ids.subject_id, self.math | self.bio)
        self.assertEqual(self._result(exam, self.sara).mark_ids.subject_id, self.math | self.cs)
        self.assertEqual(self._result(exam, self.ali).exam_roll_no, 'TMT-0001')

        self._set(exam, self.ali, self.math, 85)
        with self.assertRaises(UserError):
            exam.action_publish()  # marks missing
        with self.assertRaises(ValidationError):
            self._set(exam, self.ali, self.bio, 120)
        self._set(exam, self.ali, self.bio, 75)
        self._set(exam, self.sara, self.math, 30)
        self._set(exam, self.sara, self.cs, 90)
        self._set(exam, self.bilal, self.math, 20)
        self._set(exam, self.bilal, self.bio, 0, absent=True)

        ali, sara, bilal = (self._result(exam, s) for s in (self.ali, self.sara, self.bilal))
        self.assertEqual((ali.total_obtained, ali.total_max, ali.percentage), (160, 200, 80))
        self.assertEqual((ali.grade, ali.grade_remarks, ali.result_status), ('A1', 'Outstanding', 'pass'))
        self.assertEqual((sara.failed_count, sara.result_status), (1, 'supplementary'))
        self.assertEqual(sara.mark_ids.filtered(lambda m: m.subject_id == self.math).grade, 'F')
        self.assertEqual((bilal.failed_count, bilal.result_status), (2, 'supplementary'))
        exam.supply_max_subjects = 1
        self.assertEqual(bilal.result_status, 'fail')
        self.assertEqual(bilal.mark_ids.filtered('is_absent').grade, 'Abs')

        exam.action_publish()
        self.assertEqual(exam.state, 'published')
        self.assertEqual((ali.position_section, sara.position_section, bilal.position_section), (1, 2, 3))
        self.assertAlmostEqual(exam.pass_rate, 100 / 3, places=2)
        self.assertEqual(self.ali.edu_mgmt_last_percentage, 80)
        with self.assertRaises(ValidationError):
            self._set(exam, self.ali, self.math, 10)
        exam.action_unpublish()
        self._set(exam, self.ali, self.math, 70)
        self.assertEqual(ali.percentage, 72.5)

    def test_tied_positions(self):
        exam = self.exam
        exam.action_generate_papers()
        exam.action_schedule()
        exam.action_start_marks()
        for student, (a, b) in ((self.ali, (80, 80)), (self.sara, (70, 90)), (self.bilal, (50, 50))):
            other = self.bio if student != self.sara else self.cs
            self._set(exam, student, self.math, a)
            self._set(exam, student, other, b)
        exam.action_publish()
        self.assertEqual([self._result(exam, s).position_section for s in (self.ali, self.sara, self.bilal)],
                         [1, 1, 3])

    def test_hec_gpa_and_cgpa(self):
        env = self.env
        bscs = env['edu.mgmt.program'].create({'name': 'T BSCS', 'code': 'T-BSCS', 'level': 'undergraduate',
                                             'study_system': 'semester'})
        pf = env['edu.mgmt.subject'].create({'name': 'Programming', 'code': 'T-CS101', 'credit_hours_theory': 3,
                                           'credit_hours_lab': 1})
        eng = env['edu.mgmt.subject'].create({'name': 'English', 'code': 'T-HU101', 'credit_hours_theory': 2})
        sem1 = env['edu.mgmt.class'].create({'name': 'Semester 1', 'program_id': bscs.id, 'subject_line_ids': [
            (0, 0, {'subject_id': pf.id}), (0, 0, {'subject_id': eng.id})]})
        sec = env['edu.mgmt.section'].create({'name': 'A', 'class_id': sem1.id, 'academic_year_id': self.year.id})
        student = self._create_student('Uni Student', cnic=False, guardian_link_ids=[])
        self._enroll(student, sec)
        hec = env.ref('edu_mgmt_exam.grading_hec')
        final = env.ref('edu_mgmt_exam.exam_type_sem_final')

        def run(name, date, pf_marks, eng_marks):
            exam = env['edu.mgmt.exam'].create({
                'name': name, 'exam_type_id': final.id, 'academic_year_id': self.year.id,
                'section_ids': [(6, 0, sec.ids)], 'grading_scale_id': hec.id, 'date_start': date})
            exam.action_generate_papers()
            exam.action_schedule()
            exam.action_start_marks()
            self._set(exam, student, pf, pf_marks)
            self._set(exam, student, eng, eng_marks)
            exam.action_publish()
            return exam.result_ids

        r1 = run('T Fall Final', '2040-12-20', 88, 72)   # A 4.0 x4, B 3.0 x2 => 22/6
        self.assertEqual(r1.mark_ids.filtered(lambda m: m.subject_id == pf).credit_hours, 4)
        self.assertAlmostEqual(r1.gpa, 22 / 6, places=2)
        self.assertAlmostEqual(r1.cgpa, 22 / 6, places=2)
        self.assertEqual(r1.mark_ids[0].pass_marks, 50)
        r2 = run('T Spring Final', '2041-05-20', 81, 45)  # A- 3.67 x4, F 0 x2 => 14.68/6
        self.assertAlmostEqual(r2.gpa, 14.68 / 6, places=2)
        self.assertEqual(r2.result_status, 'supplementary')
        self.assertAlmostEqual(r2.cgpa, (22 + 14.68) / 12, places=2)
        self.assertAlmostEqual(student.edu_mgmt_cgpa, (22 + 14.68) / 12, places=2)
        html, _ = env['ir.actions.report']._render_qweb_html('edu_mgmt_exam.action_report_transcript', student.ids)
        self.assertIn(b'Spring Final', html)

    def test_reports(self):
        exam = self.exam
        exam.action_generate_papers()
        exam.action_schedule()
        exam.action_start_marks()
        for student in (self.ali, self.sara, self.bilal):
            for mark in self._result(exam, student).mark_ids:
                mark.theory_marks = 60
        exam.action_publish()
        Report = self.env['ir.actions.report']
        checks = [
            ('edu_mgmt_exam.action_report_date_sheet', exam.ids, b'Date Sheet'),
            ('edu_mgmt_exam.action_report_tabulation', exam.ids, b'Tabulation Sheet'),
            ('edu_mgmt_exam.action_report_award_list', exam.paper_ids[:1].ids, b'Award List'),
            ('edu_mgmt_exam.action_report_result_card', exam.result_ids.ids, b'RESULT CARD'),
            ('edu_mgmt_exam.action_report_roll_slip', exam.result_ids.ids, b'ROLL NUMBER SLIP'),
        ]
        for report, ids, needle in checks:
            html, _ = Report._render_qweb_html(report, ids)
            self.assertIn(needle, html, report)
