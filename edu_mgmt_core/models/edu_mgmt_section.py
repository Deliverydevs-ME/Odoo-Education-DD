from odoo import api, fields, models


class EduMgmtSection(models.Model):
    _name = 'edu.mgmt.section'
    _description = 'Section / Student Group / Batch'
    _inherit = ['mail.thread']
    _order = 'academic_year_id desc, class_id, name'
    _rec_names_search = ['name', 'class_id.name', 'class_id.program_id.code']

    name = fields.Char(required=True, tracking=True, help='e.g. A, Blue, Morning-1, F26-A')
    class_id = fields.Many2one('edu.mgmt.class', required=True, tracking=True, index=True)
    program_id = fields.Many2one(related='class_id.program_id', store=True)
    academic_year_id = fields.Many2one(
        'edu.mgmt.academic.year', required=True, tracking=True, index=True,
        default=lambda self: self.env['edu.mgmt.academic.year']._get_current())
    campus_id = fields.Many2one('edu.mgmt.campus', tracking=True)
    shift = fields.Selection([
        ('morning', 'Morning'),
        ('evening', 'Evening'),
        ('weekend', 'Weekend'),
    ], default='morning', required=True)
    gender = fields.Selection([
        ('boys', 'Boys'),
        ('girls', 'Girls'),
        ('co', 'Co-Education'),
    ], default='co', required=True)
    medium = fields.Selection([
        ('english', 'English Medium'),
        ('urdu', 'Urdu Medium'),
        ('sindhi', 'Sindhi Medium'),
        ('bilingual', 'Bilingual'),
    ], default='english')
    class_teacher_id = fields.Many2one(
        'hr.employee', string='Class Teacher / Advisor', tracking=True,
        domain="[('edu_mgmt_is_teacher', '=', True)]")
    room_id = fields.Many2one('edu.mgmt.room')
    capacity = fields.Integer(default=40)
    enrollment_ids = fields.One2many('edu.mgmt.enrollment', 'section_id')
    student_count = fields.Integer(compute='_compute_student_count')
    seats_available = fields.Integer(compute='_compute_student_count')
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('section_uniq', 'unique(name, class_id, academic_year_id, campus_id, shift)', 'This section already exists for the class, year, campus and shift.'),
    ]

    @api.depends('enrollment_ids.state')
    def _compute_student_count(self):
        data = self.env['edu.mgmt.enrollment']._read_group(
            [('section_id', 'in', self.ids), ('state', '=', 'enrolled')],
            ['section_id'], ['__count'])
        counts = {section.id: count for section, count in data}
        for section in self:
            section.student_count = counts.get(section.id, 0)
            section.seats_available = section.capacity - section.student_count

    @api.depends('name', 'class_id.display_name', 'academic_year_id.name')
    def _compute_display_name(self):
        for section in self:
            section.display_name = (
                f'{section.class_id.display_name} - {section.name} ({section.academic_year_id.name})')

    def action_view_students(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Students'),
            'res_model': 'edu.mgmt.student',
            'view_mode': 'list,kanban,form',
            'domain': [('enrollment_ids.section_id', '=', self.id),
                       ('enrollment_ids.state', '=', 'enrolled')],
        }

    def action_promote(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Promote Students'),
            'res_model': 'edu.mgmt.promotion.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_section_id': self.id},
        }
