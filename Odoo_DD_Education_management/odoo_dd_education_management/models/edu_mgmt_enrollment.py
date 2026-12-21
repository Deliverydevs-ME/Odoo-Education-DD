from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EduMgmtEnrollment(models.Model):
    _name = 'edu.mgmt.enrollment'
    _description = 'Program Enrollment'
    _inherit = ['mail.thread']
    _order = 'academic_year_id desc, section_id, roll_no_int, id'

    name = fields.Char(compute='_compute_name', store=True)
    student_id = fields.Many2one('edu.mgmt.student', required=True, ondelete='cascade', index=True,
                                 tracking=True)
    section_id = fields.Many2one('edu.mgmt.section', required=True, index=True, tracking=True)
    class_id = fields.Many2one(related='section_id.class_id', store=True)
    program_id = fields.Many2one(related='section_id.program_id', store=True)
    academic_year_id = fields.Many2one(related='section_id.academic_year_id', store=True)
    campus_id = fields.Many2one(related='section_id.campus_id', store=True)
    shift = fields.Selection(related='section_id.shift', store=True)
    roll_no = fields.Char(tracking=True, copy=False)
    roll_no_int = fields.Integer(compute='_compute_roll_no_int', store=True)
    enrollment_date = fields.Date(default=fields.Date.context_today, required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('enrolled', 'Enrolled'),
        ('promoted', 'Promoted'),
        ('repeated', 'Repeated / Detained'),
        ('completed', 'Completed'),
        ('left', 'Left'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True)
    elective_subject_ids = fields.Many2many(
        'edu.mgmt.subject', string='Elective Subjects',
        domain="[('id', 'in', available_elective_ids)]")
    available_elective_ids = fields.Many2many('edu.mgmt.subject', compute='_compute_subjects')
    subject_ids = fields.Many2many('edu.mgmt.subject', compute='_compute_subjects',
                                   string='Registered Subjects')
    previous_enrollment_id = fields.Many2one('edu.mgmt.enrollment', readonly=True, copy=False)
    note = fields.Text()
    company_id = fields.Many2one(related='section_id.company_id', store=True)

    _sql_constraints = [
        ('student_section_uniq', 'unique(student_id, section_id)', 'The student is already enrolled in this section.'),
    ]

    @api.depends('student_id.name', 'section_id.display_name')
    def _compute_name(self):
        for rec in self:
            rec.name = f'{rec.student_id.name or ""} - {rec.section_id.display_name or ""}'

    @api.depends('roll_no')
    def _compute_roll_no_int(self):
        for rec in self:
            digits = ''.join(ch for ch in (rec.roll_no or '') if ch.isdigit())
            rec.roll_no_int = int(digits[-9:]) if digits else 0

    @api.depends('class_id.subject_line_ids', 'elective_subject_ids')
    def _compute_subjects(self):
        for rec in self:
            lines = rec.class_id.subject_line_ids
            rec.available_elective_ids = lines.filtered(
                lambda l: l.requirement == 'elective').subject_id
            rec.subject_ids = lines.filtered(
                lambda l: l.requirement == 'compulsory').subject_id | rec.elective_subject_ids

    @api.constrains('student_id', 'state', 'academic_year_id')
    def _check_single_active(self):
        for rec in self.filtered(lambda r: r.state == 'enrolled'):
            duplicate = self.search_count([
                ('id', '!=', rec.id),
                ('student_id', '=', rec.student_id.id),
                ('academic_year_id', '=', rec.academic_year_id.id),
                ('program_id', '=', rec.program_id.id),
                ('state', '=', 'enrolled'),
            ])
            if duplicate:
                raise ValidationError(self.env._(
                    '%(student)s already has an active enrollment in %(program)s for %(year)s.',
                    student=rec.student_id.name, program=rec.program_id.name,
                    year=rec.academic_year_id.name))

    def _next_roll_no(self, section):
        enrollments = self.search([('section_id', '=', section.id)])
        return str(max(enrollments.mapped('roll_no_int') or [0]) + 1)

    @api.model_create_multi
    def create(self, vals_list):
        records = self.browse()
        # create one by one so consecutive roll numbers are assigned within a batch
        for vals in vals_list:
            if not vals.get('roll_no') and vals.get('section_id'):
                vals['roll_no'] = self._next_roll_no(self.env['edu.mgmt.section'].browse(vals['section_id']))
            records |= super().create([vals])
        return records

    def action_enroll(self):
        for rec in self:
            if rec.section_id.seats_available <= 0:
                raise ValidationError(self.env._(
                    'Section %(section)s is full (capacity %(cap)s).',
                    section=rec.section_id.display_name, cap=rec.section_id.capacity))
            rec.state = 'enrolled'
            if rec.student_id.state == 'draft':
                rec.student_id.state = 'active'
            if not rec.student_id.campus_id:
                rec.student_id.campus_id = rec.campus_id

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_draft(self):
        self.write({'state': 'draft'})
