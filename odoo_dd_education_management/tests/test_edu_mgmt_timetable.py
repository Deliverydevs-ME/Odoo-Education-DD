from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtTimetable(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Emp = env['hr.employee']
        cls.t1 = Emp.create({'name': 'T Teacher One', 'edu_mgmt_is_teacher': True})
        cls.t2 = Emp.create({'name': 'T Teacher Two', 'edu_mgmt_is_teacher': True})
        Timing = env['edu.mgmt.timing']
        cls.p1 = Timing.create({'name': 'T-P1', 'start_time': 8.25, 'end_time': 9.0, 'sequence': 1})
        cls.brk = Timing.create({'name': 'T-Break', 'start_time': 9.0, 'end_time': 9.5, 'is_break': True, 'sequence': 2})
        cls.p2 = Timing.create({'name': 'T-P2', 'start_time': 9.5, 'end_time': 10.25, 'sequence': 3})
        cls.room = env['edu.mgmt.room'].create({'name': 'T-Room'})
        cls.section_9b = env['edu.mgmt.section'].create({
            'name': 'B', 'class_id': cls.class_9.id, 'academic_year_id': cls.year.id})
        cls.tt_a = env['edu.mgmt.timetable'].create({
            'section_id': cls.section_9a.id,
            'line_ids': [
                (0, 0, {'weekday': '0', 'timing_id': cls.p1.id, 'subject_id': cls.math.id,
                        'teacher_id': cls.t1.id, 'room_id': cls.room.id}),
                (0, 0, {'weekday': '0', 'timing_id': cls.brk.id, 'note': 'Lunch'}),
                (0, 0, {'weekday': '0', 'timing_id': cls.p2.id, 'subject_id': cls.bio.id, 'teacher_id': cls.t2.id}),
            ]})
        cls.tt_a.action_activate()

    def test_display_and_load(self):
        self.assertEqual(self.p1.display_name, 'T-P1 (8:15 AM - 9:00 AM)')
        self.assertEqual(self.p1.duration, 45)
        self.assertEqual(self.t1.edu_mgmt_weekly_load, 1)
        timings, days, cells = self.tt_a._grid()
        self.assertEqual(timings, self.p1 | self.brk | self.p2)
        self.assertEqual(days, [('0', 'Monday')])

    def test_teacher_and_room_clash(self):
        tt_b = self.env['edu.mgmt.timetable'].create({'section_id': self.section_9b.id})
        tt_b.action_activate()
        with self.assertRaises(ValidationError):
            self.env['edu.mgmt.timetable.line'].create({
                'timetable_id': tt_b.id, 'weekday': '0', 'timing_id': self.p1.id, 'teacher_id': self.t1.id})
        with self.assertRaises(ValidationError):
            self.env['edu.mgmt.timetable.line'].create({
                'timetable_id': tt_b.id, 'weekday': '0', 'timing_id': self.p1.id,
                'teacher_id': self.t2.id, 'room_id': self.room.id})
        # same teacher another day is fine
        self.env['edu.mgmt.timetable.line'].create({
            'timetable_id': tt_b.id, 'weekday': '1', 'timing_id': self.p1.id, 'teacher_id': self.t1.id})
        # drafts never clash
        draft = self.env['edu.mgmt.timetable'].create({'section_id': self.section_9b.id})
        self.env['edu.mgmt.timetable.line'].create({
            'timetable_id': draft.id, 'weekday': '0', 'timing_id': self.p1.id, 'teacher_id': self.t1.id})

    def test_activation_replaces_previous(self):
        new = self.tt_a.copy()
        new.action_activate()
        self.assertEqual(self.tt_a.state, 'archived')
        self.assertEqual(new.state, 'active')

    def test_substitution(self):
        monday = date(2040, 4, 2)
        lecture = self.tt_a.line_ids.filtered(lambda l: l.teacher_id == self.t1)
        with self.assertRaises(ValidationError):
            # t2 is not busy at P1 but cannot substitute twice at the same time
            sub = self.env['edu.mgmt.substitution'].create({
                'date': monday, 'absent_teacher_id': self.t1.id, 'line_id': lecture.id,
                'substitute_teacher_id': self.t2.id})
            self.env['edu.mgmt.substitution'].create({
                'date': monday, 'absent_teacher_id': self.t1.id, 'line_id': lecture.id,
                'substitute_teacher_id': self.t2.id})
        sub = self.env['edu.mgmt.substitution'].create({
            'date': monday, 'absent_teacher_id': self.t1.id, 'line_id': lecture.id,
            'substitute_teacher_id': self.t2.id})
        sub.action_confirm()
        self.assertEqual(sub.weekday, '0')
        # t1 is absent at P2 too, but t2 already teaches at P2 on Monday -> cannot substitute
        lecture_p2 = self.tt_a.line_ids.filtered(lambda l: l.timing_id == self.p2)
        lecture_p2.teacher_id = self.t1
        t3 = self.env['hr.employee'].create({'name': 'T Teacher Three', 'edu_mgmt_is_teacher': True})
        tt_b = self.env['edu.mgmt.timetable'].create({
            'section_id': self.section_9b.id,
            'line_ids': [(0, 0, {'weekday': '0', 'timing_id': self.p2.id, 'teacher_id': t3.id})]})
        tt_b.action_activate()
        with self.assertRaises(ValidationError):
            self.env['edu.mgmt.substitution'].create({
                'date': monday, 'absent_teacher_id': self.t1.id, 'line_id': lecture_p2.id,
                'substitute_teacher_id': t3.id})

    def test_reports(self):
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_timetable.action_report_section_timetable', self.tt_a.ids)
        self.assertIn(b'T Teacher One', html)
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_timetable.action_report_teacher_timetable', self.t1.ids)
        self.assertIn(b'Mathematics', html)
