from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from .utils import check_cnic, normalize_cnic


class EduMgmtStudent(models.Model):
    _name = 'edu.mgmt.student'
    _description = 'Student'
    _inherits = {'res.partner': 'partner_id'}
    _check_inherits_access = False  # Odoo 20: own ir.access rows decide, as in Odoo 19
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'registration_no desc, id desc'
    _rec_names_search = ['name', 'registration_no', 'cnic', 'father_name']

    partner_id = fields.Many2one('res.partner', required=True, ondelete='restrict', index=True)
    registration_no = fields.Char(
        string='Registration No.', copy=False, readonly=True, index=True, default='New', tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('left', 'Left / Transferred'),
        ('struck_off', 'Struck Off'),
        ('graduated', 'Graduated / Alumni'),
    ], string='Status', default='draft', required=True, tracking=True)

    # Personal information
    father_name = fields.Char(tracking=True)
    mother_name = fields.Char()
    gender = fields.Selection([('male', 'Male'), ('female', 'Female'), ('other', 'Other')],
                              tracking=True)
    date_of_birth = fields.Date(tracking=True)
    age = fields.Integer(compute='_compute_age')
    place_of_birth = fields.Char()
    cnic = fields.Char(string='B-Form / CNIC No.', tracking=True,
                       help='NADRA B-Form (Form-B) for under 18, CNIC for adults.')
    nationality_id = fields.Many2one(
        'res.country', string='Nationality', default=lambda self: self.env.ref('base.pk', False))
    religion = fields.Selection([
        ('islam', 'Islam'),
        ('christianity', 'Christianity'),
        ('hinduism', 'Hinduism'),
        ('sikhism', 'Sikhism'),
        ('other', 'Other'),
    ], default='islam', help='Decides Islamiyat or Ethics as compulsory subject.')
    sect = fields.Char()
    mother_tongue = fields.Char()
    blood_group = fields.Selection([
        ('a+', 'A+'), ('a-', 'A-'), ('b+', 'B+'), ('b-', 'B-'),
        ('ab+', 'AB+'), ('ab-', 'AB-'), ('o+', 'O+'), ('o-', 'O-'),
    ])
    domicile_state_id = fields.Many2one(
        'res.country.state', string='Domicile Province',
        domain="[('country_id.code', '=', 'PK')]")
    domicile_district = fields.Char()
    area_type = fields.Selection([('urban', 'Urban'), ('rural', 'Rural')])

    # Special status (quotas & concessions)
    category_id = fields.Many2one('edu.mgmt.student.category', string='Category / Quota', tracking=True)
    is_hafiz = fields.Boolean(string='Hafiz-e-Quran', tracking=True)
    is_disabled = fields.Boolean(string='Special Person (Disability)')
    disability_details = fields.Char()
    is_orphan = fields.Boolean(string='Orphan')
    is_staff_child = fields.Boolean(string='Staff Child')
    is_overseas = fields.Boolean(string='Overseas Pakistani / Foreign')

    # Guardians
    guardian_link_ids = fields.One2many('edu.mgmt.student.guardian', 'student_id', string='Guardians')
    primary_guardian_id = fields.Many2one(
        'edu.mgmt.guardian', compute='_compute_primary_guardian', store=True, string='Primary Guardian')
    sibling_ids = fields.Many2many('edu.mgmt.student', compute='_compute_siblings', string='Siblings')
    sibling_count = fields.Integer(compute='_compute_siblings')
    emergency_contact = fields.Char()
    emergency_phone = fields.Char()

    # Academic
    admission_date = fields.Date(default=fields.Date.context_today, tracking=True)
    campus_id = fields.Many2one('edu.mgmt.campus', tracking=True)
    previous_institution = fields.Char()
    previous_class = fields.Char()
    enrollment_ids = fields.One2many('edu.mgmt.enrollment', 'student_id', string='Enrollments')
    current_enrollment_id = fields.Many2one(
        'edu.mgmt.enrollment', compute='_compute_current_enrollment', store=True)
    section_id = fields.Many2one(related='current_enrollment_id.section_id', store=True, string='Section')
    class_id = fields.Many2one(related='current_enrollment_id.class_id', store=True, string='Class')
    program_id = fields.Many2one(related='current_enrollment_id.program_id', store=True, string='Program')
    academic_year_id = fields.Many2one(
        related='current_enrollment_id.academic_year_id', store=True, string='Academic Year')
    roll_no = fields.Char(related='current_enrollment_id.roll_no', store=True)

    # Health & misc
    medical_conditions = fields.Text()
    allergies = fields.Char()
    leaving_date = fields.Date(readonly=True, copy=False, tracking=True)
    leaving_reason = fields.Char(readonly=True, copy=False)
    leaving_certificate_no = fields.Char(string='SLC No.', readonly=True, copy=False)
    conduct = fields.Selection([
        ('excellent', 'Excellent'),
        ('very_good', 'Very Good'),
        ('good', 'Good'),
        ('satisfactory', 'Satisfactory'),
    ], readonly=True, copy=False)
    active = fields.Boolean(default=True)

    _registration_no_uniq = models.Constraint(
        'unique(registration_no)', 'The registration number must be unique.')

    @api.depends('date_of_birth')
    def _compute_age(self):
        today = fields.Date.context_today(self)
        for student in self:
            student.age = relativedelta(today, student.date_of_birth).years if student.date_of_birth else 0

    @api.depends('guardian_link_ids.is_primary', 'guardian_link_ids.guardian_id')
    def _compute_primary_guardian(self):
        for student in self:
            links = student.guardian_link_ids
            primary = links.filtered('is_primary')[:1] or links[:1]
            student.primary_guardian_id = primary.guardian_id

    @api.depends('guardian_link_ids.guardian_id')
    def _compute_siblings(self):
        for student in self:
            siblings = (student.guardian_link_ids.guardian_id.student_link_ids.student_id
                        - student._origin - student)
            student.sibling_ids = siblings
            student.sibling_count = len(siblings)

    @api.depends('enrollment_ids.state', 'enrollment_ids.academic_year_id.date_start')
    def _compute_current_enrollment(self):
        for student in self:
            enrolled = student.enrollment_ids.filtered(lambda e: e.state == 'enrolled')
            student.current_enrollment_id = enrolled.sorted(
                lambda e: (e.academic_year_id.date_start or fields.Date.today(), e.id), reverse=True)[:1]

    @api.constrains('cnic')
    def _check_cnic(self):
        for student in self:
            check_cnic(self.env, student.cnic, self.env._('B-Form / CNIC'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('registration_no', 'New') == 'New':
                vals['registration_no'] = self.env['ir.sequence'].next_by_code('edu.mgmt.student') or 'New'
            if vals.get('cnic'):
                vals['cnic'] = normalize_cnic(vals['cnic'])
        students = super().create(vals_list)
        for student in students:
            student.partner_id.ref = student.registration_no
        return students

    def write(self, vals):
        if vals.get('cnic'):
            vals['cnic'] = normalize_cnic(vals['cnic'])
        return super().write(vals)

    @api.depends('name', 'registration_no')
    def _compute_display_name(self):
        for student in self:
            student.display_name = (
                f'[{student.registration_no}] {student.name}'
                if student.registration_no and student.registration_no != 'New' else student.name)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_activate(self):
        self.write({'state': 'active'})

    def action_suspend(self):
        self.write({'state': 'suspended'})

    def action_strike_off(self):
        self.write({'state': 'struck_off'})
        self.enrollment_ids.filtered(lambda e: e.state == 'enrolled').write({'state': 'left'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_leave(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Issue Leaving Certificate'),
            'res_model': 'edu.mgmt.leaving.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_student_ids': self.ids},
        }

    def action_view_enrollments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Enrollments'),
            'res_model': 'edu.mgmt.enrollment',
            'view_mode': 'list,form',
            'domain': [('student_id', '=', self.id)],
            'context': {'default_student_id': self.id},
        }

    def action_view_siblings(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Siblings'),
            'res_model': 'edu.mgmt.student',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.sibling_ids.ids)],
        }
