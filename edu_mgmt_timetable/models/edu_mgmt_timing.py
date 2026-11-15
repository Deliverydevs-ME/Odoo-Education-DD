from odoo import api, fields, models
from odoo.exceptions import ValidationError

WEEKDAYS = [
    ('0', 'Monday'),
    ('1', 'Tuesday'),
    ('2', 'Wednesday'),
    ('3', 'Thursday'),
    ('4', 'Friday'),
    ('5', 'Saturday'),
    ('6', 'Sunday'),
]


def float_to_time(value):
    hours = int(value)
    minutes = int(round((value - hours) * 60))
    if minutes == 60:
        hours, minutes = hours + 1, 0
    suffix = 'AM' if hours < 12 else 'PM'
    return f'{(hours - 1) % 12 + 1}:{minutes:02d} {suffix}'


class EduMgmtTiming(models.Model):
    _name = 'edu.mgmt.timing'
    _description = 'Period / Bell Timing'
    _order = 'shift, sequence, start_time'

    name = fields.Char(required=True, help='e.g. Period 1, Assembly, Lunch Break')
    sequence = fields.Integer(default=10)
    start_time = fields.Float(required=True)
    end_time = fields.Float(required=True)
    duration = fields.Integer(string='Minutes', compute='_compute_duration', store=True)
    is_break = fields.Boolean(string='Break / Assembly')
    shift = fields.Selection([('morning', 'Morning'), ('evening', 'Evening'), ('weekend', 'Weekend')],
                             default='morning', required=True)
    friday_timing = fields.Boolean(
        string='Friday Only', help='Separate (shorter) timing used on Fridays for Jumu\'ah.')
    campus_id = fields.Many2one('edu.mgmt.campus')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    @api.depends('start_time', 'end_time')
    def _compute_duration(self):
        for rec in self:
            rec.duration = int(round((rec.end_time - rec.start_time) * 60))

    @api.constrains('start_time', 'end_time')
    def _check_times(self):
        for rec in self:
            if not (0 <= rec.start_time < rec.end_time <= 24):
                raise ValidationError(self.env._('Period "%s" must start before it ends.', rec.name))

    @api.depends('name', 'start_time', 'end_time')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = (f'{rec.name} ({float_to_time(rec.start_time)} - '
                                f'{float_to_time(rec.end_time)})')
