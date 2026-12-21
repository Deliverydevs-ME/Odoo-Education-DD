from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

STATUSES = [
    ('present', 'Present'),
    ('absent', 'Absent'),
    ('late', 'Late'),
    ('leave', 'Leave'),
    ('half_day', 'Half Day'),
]
# statuses counted as attended when computing percentages
ATTENDED = ('present', 'late', 'half_day')


class EduMgmtAttendanceSheet(models.Model):
    _name = 'edu.mgmt.attendance.sheet'
    _description = 'Attendance Sheet'
    _inherit = ['mail.thread']
    _order = 'date desc, section_id, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    section_id = fields.Many2one('edu.mgmt.section', required=True, index=True, tracking=True,
                                 domain="[('academic_year_id.is_current', '=', True)]")
    class_id = fields.Many2one(related='section_id.class_id', store=True)
    academic_year_id = fields.Many2one(related='section_id.academic_year_id', store=True)
    date = fields.Date(required=True, default=fields.Date.context_today, index=True, tracking=True)
    mode = fields.Selection([('daily', 'Daily'), ('subject', 'Subject / Lecture')],
                            required=True, default='daily')
    subject_id = fields.Many2one('edu.mgmt.subject')
    teacher_id = fields.Many2one(
        'hr.employee', string='Taken By', domain="[('edu_mgmt_is_teacher', '=', True)]",
        default=lambda self: self.env.user.employee_id)
    state = fields.Selection([('draft', 'Draft'), ('done', 'Submitted')], default='draft',
                             required=True, tracking=True)
    line_ids = fields.One2many('edu.mgmt.attendance.line', 'sheet_id', string='Students')
    present_count = fields.Integer(compute='_compute_counts', store=True)
    absent_count = fields.Integer(compute='_compute_counts', store=True)
    late_count = fields.Integer(compute='_compute_counts', store=True)
    leave_count = fields.Integer(compute='_compute_counts', store=True)
    total_count = fields.Integer(compute='_compute_counts', store=True)
    attendance_rate = fields.Float(compute='_compute_counts', store=True, string='Attendance %')
    company_id = fields.Many2one(related='section_id.company_id', store=True)

    @api.depends('section_id.display_name', 'date', 'subject_id.name')
    def _compute_name(self):
        for sheet in self:
            parts = [sheet.section_id.display_name, str(sheet.date or '')]
            if sheet.mode == 'subject' and sheet.subject_id:
                parts.append(sheet.subject_id.name)
            sheet.name = ' - '.join(p for p in parts if p)

    @api.depends('line_ids.status')
    def _compute_counts(self):
        for sheet in self:
            statuses = sheet.line_ids.mapped('status')
            sheet.present_count = statuses.count('present') + statuses.count('half_day')
            sheet.absent_count = statuses.count('absent')
            sheet.late_count = statuses.count('late')
            sheet.leave_count = statuses.count('leave')
            sheet.total_count = len(statuses)
            attended = sum(1 for s in statuses if s in ATTENDED)
            sheet.attendance_rate = attended / len(statuses) * 100.0 if statuses else 0.0

    @api.constrains('section_id', 'date', 'mode', 'subject_id')
    def _check_unique(self):
        for sheet in self:
            if sheet.mode == 'subject' and not sheet.subject_id:
                raise ValidationError(self.env._('Select the subject for a subject-wise attendance sheet.'))
            duplicate = self.search_count([
                ('id', '!=', sheet.id), ('section_id', '=', sheet.section_id.id), ('date', '=', sheet.date),
                ('mode', '=', sheet.mode), ('subject_id', '=', sheet.subject_id.id),
            ])
            if duplicate:
                raise ValidationError(self.env._('Attendance for %s is already taken.', sheet.name))

    def _prepare_lines(self):
        self.ensure_one()
        enrollments = self.env['edu.mgmt.enrollment'].search([
            ('section_id', '=', self.section_id.id), ('state', '=', 'enrolled')])
        if self.mode == 'subject' and self.subject_id:
            enrollments = enrollments.filtered(lambda e: self.subject_id in e.subject_ids)
        leaves = self.env['edu.mgmt.leave.request'].search([
            ('student_id', 'in', enrollments.student_id.ids), ('state', '=', 'approved'),
            ('date_from', '<=', self.date), ('date_to', '>=', self.date)])
        on_leave = leaves.student_id
        return [(0, 0, {
            'student_id': e.student_id.id,
            'roll_no': e.roll_no,
            'status': 'leave' if e.student_id in on_leave else 'present',
        }) for e in enrollments.sorted(lambda e: (e.roll_no_int, e.student_id.name))]

    @api.model_create_multi
    def create(self, vals_list):
        sheets = super().create(vals_list)
        for sheet in sheets.filtered(lambda s: not s.line_ids):
            sheet.line_ids = sheet._prepare_lines()
        return sheets

    def action_load_students(self):
        for sheet in self:
            existing = sheet.line_ids.student_id
            sheet.line_ids = [cmd for cmd in sheet._prepare_lines() if cmd[2]['student_id'] not in existing.ids]

    def action_mark_all_present(self):
        self.line_ids.filtered(lambda l: l.status != 'leave').write({'status': 'present'})

    def action_done(self):
        for sheet in self:
            if not sheet.line_ids:
                raise UserError(self.env._('There are no students on %s.', sheet.name))
            sheet.state = 'done'
            if sheet.company_id.edu_mgmt_notify_absent:
                sheet.line_ids.filtered(lambda l: l.status == 'absent')._notify_absent()

    def action_draft(self):
        self.write({'state': 'draft'})


class EduMgmtAttendanceLine(models.Model):
    _name = 'edu.mgmt.attendance.line'
    _description = 'Attendance Line'
    _order = 'date desc, roll_no_sort, id'

    sheet_id = fields.Many2one('edu.mgmt.attendance.sheet', required=True, ondelete='cascade', index=True)
    student_id = fields.Many2one('edu.mgmt.student', required=True, index=True)
    roll_no = fields.Char()
    roll_no_sort = fields.Integer(compute='_compute_roll_no_sort', store=True)
    status = fields.Selection(STATUSES, required=True, default='present')
    remark = fields.Char()
    date = fields.Date(related='sheet_id.date', store=True, index=True)
    section_id = fields.Many2one(related='sheet_id.section_id', store=True)
    class_id = fields.Many2one(related='sheet_id.class_id', store=True)
    academic_year_id = fields.Many2one(related='sheet_id.academic_year_id', store=True)
    mode = fields.Selection(related='sheet_id.mode', store=True)
    subject_id = fields.Many2one(related='sheet_id.subject_id', store=True)
    sheet_state = fields.Selection(related='sheet_id.state', store=True, string='Sheet Status')
    guardian_id = fields.Many2one(related='student_id.primary_guardian_id')
    absent_notified = fields.Boolean(readonly=True, copy=False)

    _sql_constraints = [
        ('sheet_student_uniq', 'unique(sheet_id, student_id)', 'A student can only appear once per attendance sheet.'),
    ]

    @api.depends('roll_no')
    def _compute_roll_no_sort(self):
        for line in self:
            digits = ''.join(ch for ch in (line.roll_no or '') if ch.isdigit())
            line.roll_no_sort = int(digits[-9:]) if digits else 0

    def _notify_absent(self):
        """E-mail the primary guardian. Override to plug SMS / WhatsApp gateways."""
        template = self.env.ref('edu_mgmt_attendance.mail_template_student_absent', raise_if_not_found=False)
        for line in self.filtered(lambda l: not l.absent_notified):
            if template and line.guardian_id.email:
                template.send_mail(line.id, force_send=False)
            line.student_id.message_post(body=self.env._(
                'Marked absent on %(date)s (%(sheet)s).', date=line.date, sheet=line.sheet_id.name))
            line.absent_notified = True
