from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    edu_mgmt_timetable_line_ids = fields.One2many('edu.mgmt.timetable.line', 'teacher_id', string='Lectures')
    edu_mgmt_weekly_load = fields.Integer(
        string='Weekly Lectures', compute='_compute_edu_mgmt_weekly_load',
        help='Number of lectures per week in active timetables (teaching load).')

    def _compute_edu_mgmt_weekly_load(self):
        data = self.env['edu.mgmt.timetable.line']._read_group(
            [('teacher_id', 'in', self.ids), ('state', '=', 'active')], ['teacher_id'], ['__count'])
        counts = {teacher.id: count for teacher, count in data}
        for employee in self:
            employee.edu_mgmt_weekly_load = counts.get(employee.id, 0)

    def _edu_mgmt_active_lectures(self):
        self.ensure_one()
        return self.env['edu.mgmt.timetable.line'].search([('teacher_id', '=', self.id), ('state', '=', 'active')])
