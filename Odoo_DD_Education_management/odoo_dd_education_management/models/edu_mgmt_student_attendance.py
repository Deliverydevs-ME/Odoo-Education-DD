from odoo import fields, models

from .edu_mgmt_attendance_sheet import ATTENDED


class EduMgmtStudent(models.Model):
    _inherit = 'edu.mgmt.student'

    edu_mgmt_att_days = fields.Integer(string='Attendance Days', compute='_compute_edu_mgmt_attendance')
    edu_mgmt_att_attended = fields.Integer(string='Days Attended', compute='_compute_edu_mgmt_attendance')
    edu_mgmt_att_absent = fields.Integer(string='Days Absent', compute='_compute_edu_mgmt_attendance')
    edu_mgmt_att_leave = fields.Integer(string='Days on Leave', compute='_compute_edu_mgmt_attendance')
    edu_mgmt_att_percentage = fields.Float(string='Attendance %', compute='_compute_edu_mgmt_attendance')
    edu_mgmt_short_attendance = fields.Boolean(string='Short Attendance', compute='_compute_edu_mgmt_attendance',
                                             search='_search_edu_mgmt_short_attendance')

    def _edu_mgmt_attendance_stats(self, academic_year=None, date_from=None, date_to=None):
        """Return {student_id: (days, attended, absent, leave)} from submitted sheets.

        Daily sheets are used when they exist for the student; otherwise subject-wise sheets.
        """
        domain = [('student_id', 'in', self.ids), ('sheet_state', '=', 'done')]
        if academic_year:
            domain.append(('academic_year_id', '=', academic_year.id))
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))
        groups = self.env['edu.mgmt.attendance.line']._read_group(
            domain, ['student_id', 'mode', 'status'], ['__count'])
        per_mode = {}
        for student, mode, status, count in groups:
            per_mode.setdefault((student.id, mode), {})[status] = count
        result = {}
        for student in self:
            counts = per_mode.get((student.id, 'daily')) or per_mode.get((student.id, 'subject')) or {}
            days = sum(counts.values())
            result[student.id] = (days, sum(counts.get(s, 0) for s in ATTENDED),
                                  counts.get('absent', 0), counts.get('leave', 0))
        return result

    def _compute_edu_mgmt_attendance(self):
        stats = {}
        for year in self.academic_year_id | self.env['edu.mgmt.academic.year']:
            students = self.filtered(lambda s, y=year: s.academic_year_id == y)
            stats.update(students._edu_mgmt_attendance_stats(academic_year=year or None))
        minimum = self.env.company.edu_mgmt_min_attendance
        for student in self:
            days, attended, absent, leave = stats.get(student.id, (0, 0, 0, 0))
            student.edu_mgmt_att_days = days
            student.edu_mgmt_att_attended = attended
            student.edu_mgmt_att_absent = absent
            student.edu_mgmt_att_leave = leave
            # approved leave does not count against the student
            effective = days - leave
            student.edu_mgmt_att_percentage = attended / effective * 100.0 if effective else 0.0
            student.edu_mgmt_short_attendance = bool(effective) and student.edu_mgmt_att_percentage < minimum

    def _search_edu_mgmt_short_attendance(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            return NotImplemented
        students = self.search([('state', '=', 'active')])
        short = students.filtered('edu_mgmt_short_attendance')
        wanted = (operator == '=') == value
        return [('id', 'in' if wanted else 'not in', short.ids)]

    def action_view_attendance(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Attendance - %s', self.name),
            'res_model': 'edu.mgmt.attendance.line',
            'view_mode': 'list,pivot',
            'domain': [('student_id', '=', self.id), ('sheet_state', '=', 'done')],
        }
