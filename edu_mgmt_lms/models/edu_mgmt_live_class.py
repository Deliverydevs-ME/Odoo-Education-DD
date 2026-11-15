from datetime import timedelta

from odoo import api, fields, models


class EduMgmtLiveClass(models.Model):
    _name = 'edu.mgmt.live.class'
    _description = 'Live / Online Class'
    _inherit = ['mail.thread']
    _order = 'start desc'

    name = fields.Char(required=True, tracking=True, help='Topic of the session')
    section_ids = fields.Many2many('edu.mgmt.section', string='Sections', required=True)
    subject_id = fields.Many2one('edu.mgmt.subject')
    channel_id = fields.Many2one('slide.channel', string='Online Course')
    teacher_id = fields.Many2one('hr.employee', string='Teacher', domain="[('edu_mgmt_is_teacher', '=', True)]",
                                 default=lambda self: self.env.user.employee_id)
    start = fields.Datetime(required=True, tracking=True)
    duration = fields.Float(default=1.0, help='Hours')
    stop = fields.Datetime(compute='_compute_stop', store=True)
    platform = fields.Selection([
        ('zoom', 'Zoom'),
        ('meet', 'Google Meet'),
        ('teams', 'Microsoft Teams'),
        ('jitsi', 'Jitsi Meet'),
        ('other', 'Other'),
    ], default='meet', required=True)
    meeting_url = fields.Char(string='Meeting Link', required=True)
    meeting_password = fields.Char(string='Meeting ID / Passcode')
    recording_url = fields.Char(string='Recording Link')
    description = fields.Html()
    state = fields.Selection([('scheduled', 'Scheduled'), ('done', 'Held'), ('cancelled', 'Cancelled')],
                             default='scheduled', required=True, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    @api.depends('start', 'duration')
    def _compute_stop(self):
        for rec in self:
            rec.stop = rec.start + timedelta(hours=rec.duration or 0) if rec.start else False

    def _is_upcoming(self):
        self.ensure_one()
        return self.state == 'scheduled' and self.stop and self.stop >= fields.Datetime.now()

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset(self):
        self.write({'state': 'scheduled'})

    def action_join(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'url': self.meeting_url, 'target': 'new'}
