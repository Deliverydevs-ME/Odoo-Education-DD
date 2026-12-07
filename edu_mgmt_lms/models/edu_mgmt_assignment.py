from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class EduMgmtAssignment(models.Model):
    _name = 'edu.mgmt.assignment'
    _description = 'Assignment / Homework'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'deadline desc, id desc'

    name = fields.Char(required=True, tracking=True)
    assignment_type = fields.Selection([
        ('homework', 'Homework'),
        ('assignment', 'Assignment'),
        ('project', 'Project'),
        ('lab', 'Lab Report'),
        ('presentation', 'Presentation'),
        ('quiz', 'Written Quiz'),
    ], default='assignment', required=True)
    section_ids = fields.Many2many('edu.mgmt.section', string='Sections', required=True)
    subject_id = fields.Many2one('edu.mgmt.subject', required=True)
    channel_id = fields.Many2one('slide.channel', string='Online Course')
    teacher_id = fields.Many2one('hr.employee', string='Teacher', domain="[('edu_mgmt_is_teacher', '=', True)]",
                                 default=lambda self: self.env.user.employee_id)
    description = fields.Html(string='Instructions')
    attachment_ids = fields.Many2many('ir.attachment', string='Reference Files')
    date_assigned = fields.Date(default=fields.Date.context_today, required=True)
    deadline = fields.Datetime(required=True, tracking=True)
    max_marks = fields.Float(default=10.0)
    allow_late = fields.Boolean(string='Accept Late Submissions', default=True)
    submission_type = fields.Selection([('file', 'File Upload'), ('text', 'Online Text'), ('both', 'File and / or Text'),
                                        ('offline', 'Offline (hard copy)')], default='both', required=True)
    state = fields.Selection([('draft', 'Draft'), ('published', 'Published'), ('closed', 'Closed')],
                             default='draft', required=True, tracking=True)
    submission_ids = fields.One2many('edu.mgmt.assignment.submission', 'assignment_id', string='Submissions')
    submitted_count = fields.Integer(compute='_compute_stats')
    graded_count = fields.Integer(compute='_compute_stats')
    student_count = fields.Integer(compute='_compute_stats')
    average_marks = fields.Float(compute='_compute_stats')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    @api.depends('submission_ids.state', 'submission_ids.marks')
    def _compute_stats(self):
        for rec in self:
            subs = rec.submission_ids
            graded = subs.filtered(lambda s: s.state == 'graded')
            rec.student_count = len(subs)
            rec.submitted_count = len(subs.filtered(lambda s: s.state in ('submitted', 'graded')))
            rec.graded_count = len(graded)
            rec.average_marks = sum(graded.mapped('marks')) / len(graded) if graded else 0.0

    @api.constrains('max_marks')
    def _check_marks(self):
        for rec in self:
            if rec.max_marks < 0:
                raise ValidationError(self.env._('Maximum marks cannot be negative.'))

    def _target_enrollments(self):
        self.ensure_one()
        enrollments = self.env['edu.mgmt.enrollment'].search([
            ('section_id', 'in', self.section_ids.ids), ('state', '=', 'enrolled')])
        return enrollments.filtered(lambda e: self.subject_id in e.subject_ids)

    def _create_submissions(self):
        Submission = self.env['edu.mgmt.assignment.submission']
        for rec in self:
            existing = rec.submission_ids.student_id
            Submission.create([{
                'assignment_id': rec.id,
                'student_id': e.student_id.id,
                'enrollment_id': e.id,
            } for e in rec._target_enrollments() if e.student_id not in existing])

    def action_publish(self):
        self.write({'state': 'published'})
        self._create_submissions()
        for rec in self:
            partners = rec.submission_ids.student_id.partner_id
            if partners:
                rec.message_post(
                    body=self.env._('New %(type)s "%(name)s" due on %(deadline)s.',
                                    type=dict(self._fields['assignment_type'].selection)[rec.assignment_type],
                                    name=rec.name, deadline=fields.Datetime.to_string(rec.deadline)),
                    partner_ids=partners.ids, subtype_xmlid='mail.mt_note')

    def action_close(self):
        self.write({'state': 'closed'})
        self.submission_ids.filtered(lambda s: s.state == 'pending').write({'state': 'missing'})

    def action_draft(self):
        if self.submission_ids.filtered(lambda s: s.state in ('submitted', 'graded')):
            raise UserError(self.env._('Students already submitted; close the assignment instead.'))
        self.submission_ids.unlink()
        self.write({'state': 'draft'})

    def action_view_submissions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Submissions - %s', self.name),
            'res_model': 'edu.mgmt.assignment.submission',
            'view_mode': 'list,form',
            'domain': [('assignment_id', '=', self.id)],
            'context': {'create': False},
        }


class EduMgmtAssignmentSubmission(models.Model):
    _name = 'edu.mgmt.assignment.submission'
    _description = 'Assignment Submission'
    _inherit = ['mail.thread']
    _order = 'assignment_id desc, roll_no_sort, id'

    assignment_id = fields.Many2one('edu.mgmt.assignment', required=True, ondelete='cascade', index=True)
    student_id = fields.Many2one('edu.mgmt.student', required=True, index=True)
    enrollment_id = fields.Many2one('edu.mgmt.enrollment')
    section_id = fields.Many2one(related='enrollment_id.section_id', store=True)
    roll_no = fields.Char(related='enrollment_id.roll_no')
    roll_no_sort = fields.Integer(related='enrollment_id.roll_no_int', store=True)
    subject_id = fields.Many2one(related='assignment_id.subject_id', store=True)
    deadline = fields.Datetime(related='assignment_id.deadline', store=True)
    max_marks = fields.Float(related='assignment_id.max_marks')
    partner_id = fields.Many2one(related='student_id.partner_id', store=True)
    state = fields.Selection([
        ('pending', 'Pending'),
        ('submitted', 'Submitted'),
        ('graded', 'Graded'),
        ('returned', 'Returned for Resubmission'),
        ('missing', 'Not Submitted'),
    ], default='pending', required=True, tracking=True)
    submitted_on = fields.Datetime(readonly=True, copy=False)
    is_late = fields.Boolean(compute='_compute_is_late', store=True)
    answer = fields.Html(string='Answer')
    attachment_ids = fields.Many2many('ir.attachment', 'edu_mgmt_submission_attachment_rel', 'submission_id',
                                      'attachment_id', string='Submitted Files')
    marks = fields.Float(tracking=True)
    feedback = fields.Text(tracking=True)
    graded_by_id = fields.Many2one('res.users', readonly=True)

    _sql_constraints = [
        ('assignment_student_uniq', 'unique(assignment_id, student_id)', 'A student has only one submission per assignment.'),
    ]

    @api.depends('submitted_on', 'deadline')
    def _compute_is_late(self):
        for sub in self:
            sub.is_late = bool(sub.submitted_on and sub.deadline and sub.submitted_on > sub.deadline)

    @api.constrains('marks')
    def _check_marks(self):
        for sub in self:
            if sub.marks < 0 or sub.marks > sub.max_marks:
                raise ValidationError(self.env._(
                    'Marks for %(student)s must be between 0 and %(max)s.', student=sub.student_id.name,
                    max=sub.max_marks))

    @api.depends('assignment_id', 'student_id')
    def _compute_display_name(self):
        for sub in self:
            sub.display_name = f'{sub.assignment_id.name} - {sub.student_id.name}'

    def _can_submit(self):
        self.ensure_one()
        assignment = self.assignment_id
        if assignment.state != 'published' or self.state not in ('pending', 'returned', 'submitted'):
            return False
        if not assignment.allow_late and fields.Datetime.now() > assignment.deadline:
            return False
        return assignment.submission_type != 'offline'

    def _submit(self, answer=None, attachments=None):
        """Called from the portal (sudo) after ownership checks."""
        self.ensure_one()
        if not self._can_submit():
            raise UserError(self.env._('This assignment can no longer be submitted.'))
        vals = {'state': 'submitted', 'submitted_on': fields.Datetime.now()}
        if answer is not None:
            vals['answer'] = answer
        if attachments:
            vals['attachment_ids'] = [(4, a.id) for a in attachments]
        self.write(vals)
        self.message_post(body=self.env._('Submitted%s.', self.env._(' (late)') if self.is_late else ''))

    def action_mark_submitted(self):
        """Teacher marks an offline (hard copy) submission as received."""
        self.write({'state': 'submitted', 'submitted_on': fields.Datetime.now()})

    def action_grade(self):
        self.write({'state': 'graded', 'graded_by_id': self.env.uid})

    def action_return(self):
        self.write({'state': 'returned'})
