from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EduMgmtLeaveRequest(models.Model):
    _name = 'edu.mgmt.leave.request'
    _description = 'Student Leave Application'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_from desc, id desc'

    student_id = fields.Many2one('edu.mgmt.student', required=True, index=True, tracking=True)
    section_id = fields.Many2one(related='student_id.section_id', store=True)
    leave_type = fields.Selection([
        ('sick', 'Sickness'),
        ('family', 'Family Event / Shadi'),
        ('emergency', 'Emergency'),
        ('travel', 'Travel / Out of City'),
        ('religious', 'Religious (Hajj / Umrah)'),
        ('other', 'Other'),
    ], required=True, default='sick')
    date_from = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    date_to = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    days = fields.Integer(compute='_compute_days', store=True)
    reason = fields.Text()
    state = fields.Selection([
        ('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved'), ('rejected', 'Rejected'),
    ], default='draft', required=True, tracking=True)
    approved_by_id = fields.Many2one('res.users', readonly=True)

    @api.depends('date_from', 'date_to')
    def _compute_days(self):
        for rec in self:
            rec.days = (rec.date_to - rec.date_from).days + 1 if rec.date_from and rec.date_to else 0

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_to < rec.date_from:
                raise ValidationError(self.env._('The leave cannot end before it starts.'))

    @api.depends('student_id', 'date_from', 'date_to')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.student_id.name or ""}: {rec.date_from} - {rec.date_to}'

    def action_submit(self):
        self.write({'state': 'submitted'})

    def action_approve(self):
        self.write({'state': 'approved', 'approved_by_id': self.env.uid})
        for rec in self:
            lines = self.env['edu.mgmt.attendance.line'].search([
                ('student_id', '=', rec.student_id.id), ('date', '>=', rec.date_from),
                ('date', '<=', rec.date_to), ('status', '=', 'absent')])
            lines.write({'status': 'leave'})

    def action_reject(self):
        self.write({'state': 'rejected'})

    def action_draft(self):
        self.write({'state': 'draft'})
