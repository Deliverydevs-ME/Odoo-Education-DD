from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .edu_mgmt_timing import WEEKDAYS


class EduMgmtSubstitution(models.Model):
    _name = 'edu.mgmt.substitution'
    _description = 'Teacher Arrangement / Substitution'
    _inherit = ['mail.thread']
    _order = 'date desc, start_time'

    date = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    absent_teacher_id = fields.Many2one('hr.employee', string='Absent Teacher', required=True,
                                        domain="[('edu_mgmt_is_teacher', '=', True)]")
    line_id = fields.Many2one(
        'edu.mgmt.timetable.line', string='Lecture', required=True,
        domain="[('teacher_id', '=', absent_teacher_id), ('state', '=', 'active'), ('weekday', '=', weekday)]")
    weekday = fields.Selection(WEEKDAYS, compute='_compute_weekday')
    section_id = fields.Many2one(related='line_id.section_id', store=True)
    subject_id = fields.Many2one(related='line_id.subject_id', store=True)
    start_time = fields.Float(related='line_id.start_time', store=True)
    substitute_teacher_id = fields.Many2one(
        'hr.employee', string='Substitute', required=True, tracking=True,
        domain="[('edu_mgmt_is_teacher', '=', True), ('id', '!=', absent_teacher_id)]")
    reason = fields.Char()
    state = fields.Selection([('draft', 'Draft'), ('confirmed', 'Confirmed'), ('cancelled', 'Cancelled')],
                             default='draft', required=True, tracking=True)

    @api.depends('date')
    def _compute_weekday(self):
        for rec in self:
            rec.weekday = str(rec.date.weekday()) if rec.date else False

    @api.constrains('substitute_teacher_id', 'line_id', 'date', 'state')
    def _check_substitute_free(self):
        for rec in self.filtered(lambda r: r.state != 'cancelled' and r.line_id):
            busy = self.env['edu.mgmt.timetable.line'].search_count([
                ('teacher_id', '=', rec.substitute_teacher_id.id),
                ('state', '=', 'active'),
                ('weekday', '=', rec.line_id.weekday),
                ('start_time', '<', rec.line_id.end_time),
                ('end_time', '>', rec.line_id.start_time),
            ])
            double = self.search_count([
                ('id', '!=', rec.id), ('date', '=', rec.date), ('state', '!=', 'cancelled'),
                ('substitute_teacher_id', '=', rec.substitute_teacher_id.id),
                ('start_time', '=', rec.line_id.start_time),
            ])
            if busy or double:
                raise ValidationError(self.env._(
                    '%s already has a lecture at that time.', rec.substitute_teacher_id.name))

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    @api.depends('date', 'line_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.date} - {rec.line_id.display_name or ""}'
