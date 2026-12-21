from datetime import date, timedelta

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtAttendance(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.father.email = 'father@example.com'
        cls.ali = cls._create_student('Ali Aslam')
        cls.sara = cls._create_student('Sara Aslam', gender='female', cnic=False)
        cls.bilal = cls._create_student('Bilal Khan', cnic=False, guardian_link_ids=[])
        cls.e_ali = cls._enroll(cls.ali, cls.section_9a)
        cls.e_sara = cls._enroll(cls.sara, cls.section_9a)
        cls.e_bilal = cls._enroll(cls.bilal, cls.section_9a)
        cls.e_ali.elective_subject_ids = cls.bio
        cls.e_sara.elective_subject_ids = cls.cs
        cls.day = date(2040, 4, 2)

    def _sheet(self, day, **kw):
        vals = {'section_id': self.section_9a.id, 'date': day}
        vals.update(kw)
        return self.env['edu.mgmt.attendance.sheet'].create(vals)

    def _line(self, sheet, student):
        return sheet.line_ids.filtered(lambda l: l.student_id == student)

    def test_sheet_loads_students_and_notifies(self):
        sheet = self._sheet(self.day)
        self.assertEqual(sheet.line_ids.student_id, self.ali | self.sara | self.bilal)
        self.assertEqual(sheet.line_ids.mapped('roll_no'), ['1', '2', '3'])
        self.assertTrue(all(l.status == 'present' for l in sheet.line_ids))
        self._line(sheet, self.ali).status = 'absent'
        self._line(sheet, self.bilal).status = 'late'
        sheet.action_done()
        self.assertEqual((sheet.present_count, sheet.absent_count, sheet.late_count), (1, 1, 1))
        self.assertAlmostEqual(sheet.attendance_rate, 200 / 3, places=2)
        ali_line = self._line(sheet, self.ali)
        self.assertTrue(ali_line.absent_notified)
        mail = self.env['mail.mail'].search([('model', '=', 'edu.mgmt.attendance.line'), ('res_id', '=', ali_line.id)])
        self.assertTrue(mail, 'absent e-mail queued for the guardian')
        self.assertIn('Ali Aslam', mail.subject)
        with self.assertRaises(ValidationError):
            self._sheet(self.day)

    def test_subject_sheet_only_registered_students(self):
        sheet = self._sheet(self.day, mode='subject', subject_id=self.bio.id)
        self.assertEqual(sheet.line_ids.student_id, self.ali)
        math_sheet = self._sheet(self.day, mode='subject', subject_id=self.math.id)
        self.assertEqual(len(math_sheet.line_ids), 3)

    def test_leave_request_and_percentage(self):
        leave = self.env['edu.mgmt.leave.request'].create({
            'student_id': self.sara.id, 'date_from': self.day + timedelta(days=1),
            'date_to': self.day + timedelta(days=2), 'leave_type': 'family'})
        self.assertEqual(leave.days, 2)
        for i in range(4):
            sheet = self._sheet(self.day + timedelta(days=i))
            if i == 2:
                self.assertEqual(self._line(sheet, self.sara).status, 'present', 'leave not approved yet')
                leave.action_submit()
                leave.action_approve()
                sheet.action_load_students()
            if i == 3:
                self._line(sheet, self.sara).status = 'absent'
            if i in (0, 1, 3):
                self._line(sheet, self.ali).status = 'absent'
            sheet.action_done()
        # day 1 sheet was created before approval: approval converts absences only; day 2 stays present
        # Ali: 1 present of 4 -> 25% => short attendance
        self.assertEqual(self.ali.edu_mgmt_att_days, 4)
        self.assertEqual(self.ali.edu_mgmt_att_absent, 3)
        self.assertAlmostEqual(self.ali.edu_mgmt_att_percentage, 25.0)
        self.assertTrue(self.ali.edu_mgmt_short_attendance)
        self.assertIn(self.ali, self.env['edu.mgmt.student'].search([('edu_mgmt_short_attendance', '=', True)]))
        # Bilal always present
        self.assertAlmostEqual(self.bilal.edu_mgmt_att_percentage, 100.0)
        self.assertFalse(self.bilal.edu_mgmt_short_attendance)

    def test_approval_converts_absent_to_leave(self):
        sheet = self._sheet(self.day)
        self._line(sheet, self.sara).status = 'absent'
        sheet.action_done()
        leave = self.env['edu.mgmt.leave.request'].create({
            'student_id': self.sara.id, 'date_from': self.day, 'date_to': self.day})
        leave.action_approve()
        self.assertEqual(self._line(sheet, self.sara).status, 'leave')
        self.assertEqual(self.sara.edu_mgmt_att_leave, 1)
        self.assertEqual(self.sara.edu_mgmt_att_percentage, 0.0)
        self.assertFalse(self.sara.edu_mgmt_short_attendance, 'only leave days: nothing to judge')
        # new sheet in the leave period is pre-filled
        leave.date_to = self.day + timedelta(days=1)
        sheet2 = self._sheet(self.day + timedelta(days=1))
        self.assertEqual(self._line(sheet2, self.sara).status, 'leave')

    def test_monthly_register(self):
        for i in range(3):
            sheet = self._sheet(self.day + timedelta(days=i))
            if i == 1:
                self._line(sheet, self.ali).status = 'absent'
            sheet.action_done()
        wizard = self.env['edu.mgmt.attendance.register.wizard'].create({
            'section_id': self.section_9a.id, 'month': '4', 'year': 2040})
        data = wizard._register_data()
        self.assertEqual(len(data['days']), 30)
        self.assertEqual(data['working_days'], [2, 3, 4])
        ali_row = next(r for r in data['rows'] if r['enrollment'].student_id == self.ali)
        self.assertEqual(ali_row['marks'], {2: 'P', 3: 'A', 4: 'P'})
        self.assertEqual(ali_row['totals']['A'], 1)
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_attendance.action_report_attendance_register', wizard.ids)
        self.assertIn(b'Attendance Register', html)
