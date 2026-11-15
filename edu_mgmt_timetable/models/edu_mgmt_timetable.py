from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .edu_mgmt_timing import WEEKDAYS, float_to_time


class EduMgmtTimetable(models.Model):
    _name = 'edu.mgmt.timetable'
    _description = 'Section Timetable'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    section_id = fields.Many2one('edu.mgmt.section', required=True, tracking=True, index=True)
    class_id = fields.Many2one(related='section_id.class_id', store=True)
    academic_year_id = fields.Many2one(related='section_id.academic_year_id', store=True)
    term_id = fields.Many2one('edu.mgmt.academic.term', domain="[('academic_year_id', '=', academic_year_id)]")
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date()
    state = fields.Selection([('draft', 'Draft'), ('active', 'Active'), ('archived', 'Closed')],
                             default='draft', required=True, tracking=True)
    line_ids = fields.One2many('edu.mgmt.timetable.line', 'timetable_id', string='Lectures', copy=True)
    company_id = fields.Many2one(related='section_id.company_id', store=True)

    @api.depends('section_id.display_name', 'term_id.name')
    def _compute_name(self):
        for rec in self:
            rec.name = ' - '.join(filter(None, [rec.section_id.display_name, rec.term_id.name]))

    def action_activate(self):
        for rec in self:
            others = self.search([('section_id', '=', rec.section_id.id), ('state', '=', 'active'),
                                  ('id', '!=', rec.id)])
            others.write({'state': 'archived', 'date_to': fields.Date.context_today(self)})
            rec.state = 'active'
            rec.line_ids._check_clashes()

    def action_close(self):
        self.write({'state': 'archived'})

    def action_draft(self):
        self.write({'state': 'draft'})

    def _grid(self, lines=None):
        """Return (timings, weekdays, cell map) for printing a weekly grid."""
        lines = lines if lines is not None else self.line_ids
        timings = lines.timing_id.sorted(lambda t: (t.start_time, t.sequence))
        days = sorted(set(lines.mapped('weekday')))
        cells = {}
        for line in lines:
            cells.setdefault((line.timing_id.id, line.weekday), self.env['edu.mgmt.timetable.line'])
            cells[(line.timing_id.id, line.weekday)] |= line
        return timings, [(d, dict(WEEKDAYS)[d]) for d in days], cells


class EduMgmtTimetableLine(models.Model):
    _name = 'edu.mgmt.timetable.line'
    _description = 'Timetable Lecture'
    _order = 'weekday, start_time'

    timetable_id = fields.Many2one('edu.mgmt.timetable', required=True, ondelete='cascade', index=True)
    section_id = fields.Many2one(related='timetable_id.section_id', store=True)
    state = fields.Selection(related='timetable_id.state', store=True)
    weekday = fields.Selection(WEEKDAYS, required=True, default='0')
    timing_id = fields.Many2one('edu.mgmt.timing', string='Period', required=True)
    start_time = fields.Float(related='timing_id.start_time', store=True)
    end_time = fields.Float(related='timing_id.end_time', store=True)
    subject_id = fields.Many2one('edu.mgmt.subject')
    teacher_id = fields.Many2one('hr.employee', string='Teacher', domain="[('edu_mgmt_is_teacher', '=', True)]",
                                 index=True)
    room_id = fields.Many2one('edu.mgmt.room')
    note = fields.Char(help='e.g. Lab, Library period, Games')

    @api.constrains('weekday', 'timing_id', 'teacher_id', 'room_id', 'timetable_id')
    def _check_clashes(self):
        for line in self.filtered(lambda l: l.timetable_id.state == 'active'):
            others = self.search([
                ('id', '!=', line.id),
                ('state', '=', 'active'),
                ('weekday', '=', line.weekday),
                ('start_time', '<', line.end_time),
                ('end_time', '>', line.start_time),
                '|', ('teacher_id', '=', line.teacher_id.id or -1), ('room_id', '=', line.room_id.id or -1),
            ])
            for other in others:
                if line.timetable_id == other.timetable_id and line.timing_id == other.timing_id:
                    raise ValidationError(self.env._(
                        '%(section)s already has a lecture on %(day)s, %(period)s.',
                        section=line.section_id.display_name, day=dict(WEEKDAYS)[line.weekday],
                        period=line.timing_id.display_name))
                what = (self.env._('Teacher %s', line.teacher_id.name)
                        if line.teacher_id and other.teacher_id == line.teacher_id
                        else self.env._('Room %s', line.room_id.name))
                raise ValidationError(self.env._(
                    'Clash: %(what)s is already booked on %(day)s %(time)s in %(section)s.',
                    what=what, day=dict(WEEKDAYS)[line.weekday],
                    time=f'{float_to_time(other.start_time)}-{float_to_time(other.end_time)}',
                    section=other.section_id.display_name))

    @api.depends('subject_id', 'teacher_id', 'timing_id', 'weekday')
    def _compute_display_name(self):
        for line in self:
            line.display_name = (f'{dict(WEEKDAYS).get(line.weekday, "")} {line.timing_id.name or ""}: '
                                 f'{line.subject_id.name or line.note or ""}')
