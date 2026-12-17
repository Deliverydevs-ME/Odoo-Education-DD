import calendar
from datetime import date

from odoo import api, fields, models

MONTHS = [(str(i), calendar.month_name[i]) for i in range(1, 13)]
STATUS_CODES = {'present': 'P', 'absent': 'A', 'late': 'L', 'leave': 'Lv', 'half_day': 'H'}


class EduMgmtAttendanceRegisterWizard(models.TransientModel):
    _name = 'edu.mgmt.attendance.register.wizard'
    _description = 'Monthly Attendance Register'

    section_id = fields.Many2one('edu.mgmt.section', required=True)
    month = fields.Selection(MONTHS, required=True, default=lambda self: str(fields.Date.today().month))
    year = fields.Integer(required=True, default=lambda self: fields.Date.today().year)

    def _period(self):
        self.ensure_one()
        last = calendar.monthrange(self.year, int(self.month))[1]
        return date(self.year, int(self.month), 1), date(self.year, int(self.month), last)

    def _register_data(self):
        """Rows of (enrollment, {day: code}, totals) from daily sheets (subject sheets if no daily)."""
        self.ensure_one()
        start, end = self._period()
        lines = self.env['edu.mgmt.attendance.line'].search([
            ('section_id', '=', self.section_id.id), ('date', '>=', start), ('date', '<=', end),
            ('sheet_state', '=', 'done')])
        mode = 'daily' if lines.filtered(lambda l: l.mode == 'daily') else 'subject'
        lines = lines.filtered(lambda l: l.mode == mode)
        enrollments = self.env['edu.mgmt.enrollment'].search([('section_id', '=', self.section_id.id)])
        enrollments = enrollments.filtered(lambda e: e.state == 'enrolled' or e.student_id in lines.student_id)
        days = list(range(1, end.day + 1))
        rows = []
        for enrollment in enrollments.sorted(lambda e: (e.roll_no_int, e.student_id.name)):
            student_lines = lines.filtered(lambda l, s=enrollment.student_id: l.student_id == s)
            marks = {}
            for line in student_lines:
                marks[line.date.day] = STATUS_CODES[line.status]
            totals = {code: list(marks.values()).count(code) for code in STATUS_CODES.values()}
            rows.append({'enrollment': enrollment, 'marks': marks, 'totals': totals})
        working_days = sorted({l.date.day for l in lines})
        weekend = {d for d in days if date(self.year, int(self.month), d).weekday() == 6}
        return {'days': days, 'rows': rows, 'working_days': working_days, 'sundays': weekend,
                'month_name': calendar.month_name[int(self.month)]}

    def action_print(self):
        return self.env.ref('edu_mgmt_attendance.action_report_attendance_register').report_action(self)
