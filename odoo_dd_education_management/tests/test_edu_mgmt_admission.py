from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtAdmission(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.cat_open = env.ref('edu_mgmt_core.category_open_merit')
        cls.cat_hafiz = env.ref('edu_mgmt_core.category_hafiz')
        cls.section_9a.capacity = 10
        cls.register = env['edu.mgmt.admission.register'].create({
            'name': 'Admissions 2026 - Class 9',
            'academic_year_id': cls.year.id,
            'program_id': cls.program.id,
            'class_id': cls.class_9.id,
            'date_start': '2026-03-01',
            'date_end': '2026-03-31',
            'min_percentage': 50.0,
            'weight_ssc': 0.0, 'weight_hssc': 0.0,
            'weight_test': 100.0, 'weight_interview': 0.0,
            'test_total_marks': 100.0,
            'hafiz_bonus': 5.0,
            'quota_ids': [
                (0, 0, {'category_id': cls.cat_open.id, 'is_open_merit': True, 'seats': 2, 'sequence': 1}),
                (0, 0, {'category_id': cls.cat_hafiz.id, 'seats': 1, 'sequence': 2}),
            ],
        })
        cls.register.action_open()

    def _apply(self, name, test_marks, middle_pct=80.0, category=None, **kw):
        vals = {
            'register_id': self.register.id,
            'applicant_name': name,
            'father_name': f'Father of {name}',
            'gender': 'male',
            'category_id': (category or self.cat_open).id,
            'test_marks': test_marks,
            'qualification_ids': [(0, 0, {
                'level': 'primary', 'passing_year': 2025,
                'total_marks': 100, 'obtained_marks': middle_pct})],
        }
        vals.update(kw)
        app = self.env['edu.mgmt.admission.application'].create(vals)
        app.action_submit()
        app.action_verify()
        return app

    def test_weights_must_total_100(self):
        with self.assertRaises(ValidationError):
            self.register.weight_test = 50.0

    def test_aggregate_eligibility_and_roll_no(self):
        app = self._apply('Ahmed', 70, is_hafiz=True)
        self.assertAlmostEqual(app.aggregate, 75.0)  # 70 test + 5 hafiz bonus
        self.assertTrue(app.is_eligible)
        self.assertTrue(app.test_roll_no)
        weak = self._apply('Weak', 90, middle_pct=40.0)
        self.assertFalse(weak.is_eligible)

    def test_duplicate_cnic_rejected(self):
        self._apply('Ahmed', 70, cnic='35202-1111111-1')
        app = self.env['edu.mgmt.admission.application'].create({
            'register_id': self.register.id, 'applicant_name': 'Ahmed again',
            'father_name': 'X', 'gender': 'male', 'cnic': '3520211111111'})
        with self.assertRaises(UserError):
            app.action_submit()

    def test_quota_wise_merit_list_and_admission(self):
        top = self._apply('Top', 95)
        second = self._apply('Second', 90)
        third = self._apply('Third', 85)
        hafiz = self._apply('Hafiz', 60, category=self.cat_hafiz, is_hafiz=True)
        hafiz_high = self._apply('Hafiz High', 97, category=self.cat_hafiz, is_hafiz=True)
        not_eligible = self._apply('Weak', 99, middle_pct=30.0)
        self.register.action_close()
        self.register.action_generate_merit_list()

        # Reserved quota first: best hafiz (102) gets the hafiz seat,
        # then open merit: Top (95) and Second (90). Hafiz 65 / Third 85 wait.
        self.assertEqual(hafiz_high.state, 'selected')
        self.assertEqual(hafiz_high.allotted_quota_id.category_id, self.cat_hafiz)
        self.assertEqual((top.state, second.state), ('selected', 'selected'))
        self.assertEqual(top.allotted_quota_id.category_id, self.cat_open)
        self.assertEqual((third.state, hafiz.state), ('waitlisted', 'waitlisted'))
        self.assertEqual(not_eligible.state, 'verified')
        self.assertEqual(hafiz_high.merit_position, 1)
        self.assertEqual(top.merit_position, 2)

        # Admit with auto section, guardian re-used by father CNIC
        top.write({'father_cnic': '35202-7654321-1', 'cnic': '35202-1234567-9'})
        second.write({'father_cnic': '3520276543211', 'cnic': '35202-1234567-8'})
        wizard = self.env['edu.mgmt.admission.admit.wizard'].create({
            'application_ids': [(6, 0, (top | second).ids)]})
        wizard.action_confirm()
        self.assertEqual(top.state, 'admitted')
        self.assertEqual(top.student_id.section_id, self.section_9a)
        self.assertEqual(top.student_id.state, 'active')
        self.assertEqual(top.student_id.primary_guardian_id, second.student_id.primary_guardian_id)
        self.assertEqual(top.student_id.sibling_ids, second.student_id)

        # 2nd merit list: one open seat freed? No - admitted keep seats, list stays stable.
        self.register.action_generate_merit_list()
        self.assertEqual(third.state, 'waitlisted')
        self.assertEqual(self.register.merit_list_no, 2)

        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_admission.action_report_merit_list', self.register.ids)
        self.assertIn(b'Hafiz High', html)
        for report in ('edu_mgmt_admission.action_report_admit_card',
                       'edu_mgmt_admission.action_report_application_form'):
            self.env['ir.actions.report']._render_qweb_html(report, third.ids)
