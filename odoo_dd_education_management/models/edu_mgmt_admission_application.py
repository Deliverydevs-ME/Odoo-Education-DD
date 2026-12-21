from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.odoo_dd_education_management.models.utils import check_cnic, normalize_cnic

SSC_LEVELS = ('ssc', 'o_level')
HSSC_LEVELS = ('hssc', 'a_level', 'dae')


class EduMgmtAdmissionApplication(models.Model):
    _name = 'edu.mgmt.admission.application'
    _description = 'Admission Application'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'register_id, merit_position, id desc'
    _rec_names_search = ['name', 'applicant_name', 'cnic', 'father_cnic']

    name = fields.Char(string='Application No.', readonly=True, copy=False, default='New', index=True)
    register_id = fields.Many2one(
        'edu.mgmt.admission.register', string='Admission Campaign', required=True, tracking=True,
        domain="[('state', 'in', ('open', 'closed', 'merit'))]", index=True)
    program_id = fields.Many2one(related='register_id.program_id', store=True)
    class_id = fields.Many2one(related='register_id.class_id', store=True)
    academic_year_id = fields.Many2one(related='register_id.academic_year_id', store=True)
    campus_id = fields.Many2one(related='register_id.campus_id', store=True)
    company_id = fields.Many2one(related='register_id.company_id', store=True)
    application_date = fields.Date(default=fields.Date.context_today, required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('verified', 'Verified'),
        ('selected', 'Selected (Merit List)'),
        ('waitlisted', 'Waiting List'),
        ('admitted', 'Admitted'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', required=True, tracking=True)

    # Applicant
    applicant_name = fields.Char(required=True, tracking=True)
    image_1920 = fields.Image(string='Photo', max_width=1024, max_height=1024)
    father_name = fields.Char(required=True)
    father_cnic = fields.Char(string='Father / Guardian CNIC')
    father_occupation = fields.Char()
    father_phone = fields.Char(string='Father / Guardian Mobile')
    guardian_relation = fields.Selection([
        ('father', 'Father'), ('mother', 'Mother'), ('brother', 'Brother'),
        ('uncle', 'Uncle'), ('grandfather', 'Grandfather'), ('other', 'Other'),
    ], default='father')
    monthly_income = fields.Float(string='Family Monthly Income')
    cnic = fields.Char(string='B-Form / CNIC No.')
    gender = fields.Selection([('male', 'Male'), ('female', 'Female'), ('other', 'Other')], required=True)
    date_of_birth = fields.Date()
    religion = fields.Selection([
        ('islam', 'Islam'), ('christianity', 'Christianity'), ('hinduism', 'Hinduism'),
        ('sikhism', 'Sikhism'), ('other', 'Other'),
    ], default='islam')
    phone = fields.Char(string='Applicant Mobile')
    email = fields.Char()
    street = fields.Char(string='Address')
    city = fields.Char()
    state_id = fields.Many2one('res.country.state', string='Province', domain="[('country_id.code', '=', 'PK')]")
    domicile_state_id = fields.Many2one(
        'res.country.state', string='Domicile Province', domain="[('country_id.code', '=', 'PK')]")
    domicile_district = fields.Char()
    area_type = fields.Selection([('urban', 'Urban'), ('rural', 'Rural')])
    category_id = fields.Many2one(
        'edu.mgmt.student.category', string='Applied Quota',
        default=lambda self: self.env.ref('edu_mgmt_core.category_open_merit', False))
    is_hafiz = fields.Boolean(string='Hafiz-e-Quran')
    is_disabled = fields.Boolean(string='Special Person (Disability)')
    is_orphan = fields.Boolean(string='Orphan')
    previous_institution = fields.Char(string='Last Institution Attended')

    # Qualifications & merit
    qualification_ids = fields.One2many('edu.mgmt.admission.qualification', 'application_id',
                                        string='Academic Record')
    ssc_percentage = fields.Float(string='SSC %', compute='_compute_percentages', store=True, digits=(16, 2))
    hssc_percentage = fields.Float(string='HSSC %', compute='_compute_percentages', store=True, digits=(16, 2))
    last_percentage = fields.Float(string='Last Qualification %', compute='_compute_percentages',
                                   store=True, digits=(16, 2))
    test_roll_no = fields.Char(string='Test Roll No.', readonly=True, copy=False)
    test_marks = fields.Float(string='Entry Test Marks', tracking=True)
    test_absent = fields.Boolean(string='Absent in Test')
    interview_marks = fields.Float(tracking=True)
    aggregate = fields.Float(string='Aggregate %', compute='_compute_aggregate', store=True, digits=(16, 3))
    is_eligible = fields.Boolean(compute='_compute_aggregate', store=True)
    eligibility_note = fields.Char(compute='_compute_aggregate', store=True)
    merit_position = fields.Integer(readonly=True, copy=False)
    merit_list_no = fields.Integer(string='Merit List #', readonly=True, copy=False)
    allotted_quota_id = fields.Many2one('edu.mgmt.admission.quota', readonly=True, copy=False)

    # Documents & fee
    doc_photo = fields.Boolean(string='Photographs')
    doc_bform = fields.Boolean(string='B-Form / CNIC Copy')
    doc_father_cnic = fields.Boolean(string='Father CNIC Copy')
    doc_ssc = fields.Boolean(string='SSC / Matric Certificate')
    doc_hssc = fields.Boolean(string='HSSC / Intermediate Certificate')
    doc_domicile = fields.Boolean(string='Domicile')
    doc_character = fields.Boolean(string='Character Certificate')
    doc_slc = fields.Boolean(string='School Leaving Certificate')
    doc_hafiz = fields.Boolean(string='Hafiz-e-Quran Certificate')
    application_fee_paid = fields.Boolean(tracking=True)
    rejection_reason = fields.Char(tracking=True)

    # Result of admission
    student_id = fields.Many2one('edu.mgmt.student', readonly=True, copy=False)
    enrollment_id = fields.Many2one('edu.mgmt.enrollment', readonly=True, copy=False)

    @api.depends('qualification_ids.percentage', 'qualification_ids.level')
    def _compute_percentages(self):
        for app in self:
            quals = app.qualification_ids
            ssc = quals.filtered(lambda q: q.level in SSC_LEVELS)[:1]
            hssc = quals.filtered(lambda q: q.level in HSSC_LEVELS)[:1]
            app.ssc_percentage = ssc.percentage
            app.hssc_percentage = hssc.percentage
            last = quals.sorted(lambda q: (q.passing_year or 0, q.id))[-1:]
            app.last_percentage = last.percentage

    @api.depends('ssc_percentage', 'hssc_percentage', 'last_percentage', 'test_marks', 'test_absent',
                 'interview_marks', 'is_hafiz', 'register_id.weight_ssc', 'register_id.weight_hssc',
                 'register_id.weight_test', 'register_id.weight_interview', 'register_id.hafiz_bonus',
                 'register_id.test_total_marks', 'register_id.interview_total_marks',
                 'register_id.min_percentage', 'register_id.test_required')
    def _compute_aggregate(self):
        for app in self:
            reg = app.register_id
            test_pct = (app.test_marks / reg.test_total_marks * 100.0) if reg.test_total_marks else 0.0
            interview_pct = ((app.interview_marks / reg.interview_total_marks * 100.0)
                             if reg.interview_total_marks else 0.0)
            aggregate = (app.ssc_percentage * reg.weight_ssc
                         + app.hssc_percentage * reg.weight_hssc
                         + test_pct * reg.weight_test
                         + interview_pct * reg.weight_interview) / 100.0
            if app.is_hafiz:
                aggregate += reg.hafiz_bonus
            app.aggregate = aggregate
            notes = []
            if reg.min_percentage and app.last_percentage < reg.min_percentage:
                notes.append(self.env._('Below minimum %(min)s%% in last qualification',
                                        min=reg.min_percentage))
            if reg.test_required and app.test_absent:
                notes.append(self.env._('Absent in entry test'))
            app.is_eligible = not notes
            app.eligibility_note = '; '.join(notes)

    @api.constrains('cnic', 'father_cnic')
    def _check_cnic(self):
        for app in self:
            check_cnic(self.env, app.cnic, self.env._('B-Form / CNIC'))
            check_cnic(self.env, app.father_cnic, self.env._('Father CNIC'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('edu.mgmt.admission.application') or 'New'
            for key in ('cnic', 'father_cnic'):
                if vals.get(key):
                    vals[key] = normalize_cnic(vals[key])
        return super().create(vals_list)

    def write(self, vals):
        for key in ('cnic', 'father_cnic'):
            if vals.get(key):
                vals[key] = normalize_cnic(vals[key])
        return super().write(vals)

    @api.depends('name', 'applicant_name')
    def _compute_display_name(self):
        for app in self:
            app.display_name = f'{app.name} - {app.applicant_name}' if app.applicant_name else app.name

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_submit(self):
        for app in self:
            if app.register_id.state != 'open':
                raise UserError(self.env._('Admissions for %s are not open.', app.register_id.name))
            duplicate = app.cnic and self.search_count([
                ('id', '!=', app.id), ('register_id', '=', app.register_id.id),
                ('cnic', '=', app.cnic), ('state', 'not in', ('cancelled', 'rejected'))])
            if duplicate:
                raise UserError(self.env._(
                    'An application with B-Form / CNIC %s already exists in this campaign.', app.cnic))
        self.write({'state': 'submitted'})

    def action_verify(self):
        for app in self:
            if not app.test_roll_no and app.register_id.test_required:
                app.test_roll_no = self.env['ir.sequence'].next_by_code('edu.mgmt.admission.test.roll')
        self.write({'state': 'verified'})

    def action_reject(self):
        self.write({'state': 'rejected'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset_draft(self):
        self.write({'state': 'draft', 'allotted_quota_id': False})

    def action_admit(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Admit Applicants'),
            'res_model': 'edu.mgmt.admission.admit.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_application_ids': self.ids},
        }

    def _find_or_create_guardian(self):
        self.ensure_one()
        Guardian = self.env['edu.mgmt.guardian']
        guardian = Guardian.browse()
        if self.father_cnic:
            guardian = Guardian.search([('cnic', '=', self.father_cnic)], limit=1)
        if not guardian:
            guardian = Guardian.create({
                'name': self.father_name,
                'cnic': self.father_cnic,
                'phone': self.father_phone,
                'occupation': self.father_occupation,
                'monthly_income': self.monthly_income,
                'street': self.street,
                'city': self.city,
                'state_id': self.state_id.id,
            })
        return guardian

    def _prepare_student_vals(self, guardian):
        self.ensure_one()
        return {
            'name': self.applicant_name,
            'image_1920': self.image_1920,
            'father_name': self.father_name,
            'cnic': self.cnic,
            'gender': self.gender,
            'date_of_birth': self.date_of_birth,
            'religion': self.religion,
            'phone': self.phone,
            'email': self.email,
            'street': self.street,
            'city': self.city,
            'state_id': self.state_id.id,
            'domicile_state_id': self.domicile_state_id.id,
            'domicile_district': self.domicile_district,
            'area_type': self.area_type,
            'category_id': (self.allotted_quota_id.category_id or self.category_id).id,
            'is_hafiz': self.is_hafiz,
            'is_disabled': self.is_disabled,
            'is_orphan': self.is_orphan,
            'campus_id': self.campus_id.id,
            'previous_institution': self.previous_institution,
            'admission_date': fields.Date.context_today(self),
            'guardian_link_ids': [(0, 0, {
                'guardian_id': guardian.id,
                'relation': self.guardian_relation or 'father',
                'is_primary': True,
            })],
        }

    def _admit(self, section):
        """Create guardian, student and confirmed enrollment for a selected applicant."""
        self.ensure_one()
        if self.state not in ('selected', 'verified', 'waitlisted'):
            raise UserError(self.env._('%s cannot be admitted in its current status.', self.display_name))
        guardian = self._find_or_create_guardian()
        student = self.env['edu.mgmt.student'].create(self._prepare_student_vals(guardian))
        enrollment = self.env['edu.mgmt.enrollment'].create({
            'student_id': student.id,
            'section_id': section.id,
        })
        enrollment.action_enroll()
        self.write({'state': 'admitted', 'student_id': student.id, 'enrollment_id': enrollment.id})
        if not self.allotted_quota_id:
            self.allotted_quota_id = (self.register_id._get_quota(self.category_id)
                                      or self.register_id._open_merit_quota())
        self.message_post(body=self.env._('Admitted as %s', student.display_name))
        return student

    def action_view_student(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'edu.mgmt.student',
            'res_id': self.student_id.id,
            'view_mode': 'form',
        }


class EduMgmtAdmissionQualification(models.Model):
    _name = 'edu.mgmt.admission.qualification'
    _description = 'Previous Qualification'
    _order = 'passing_year, id'

    application_id = fields.Many2one('edu.mgmt.admission.application', required=True, ondelete='cascade')
    level = fields.Selection([
        ('primary', 'Primary / Middle'),
        ('ssc', 'SSC / Matric'),
        ('o_level', 'O-Level'),
        ('hssc', 'HSSC / Intermediate'),
        ('a_level', 'A-Level'),
        ('dae', 'DAE / Diploma'),
        ('bachelor', 'Bachelor (14 / 16 years)'),
        ('master', 'Master / MS / MPhil'),
        ('other', 'Other'),
    ], required=True, default='ssc')
    group = fields.Char(string='Group / Discipline', help='e.g. Science, Pre-Medical, ICS, Arts')
    board_id = fields.Many2one('edu.mgmt.board', string='Board / University')
    institution = fields.Char()
    roll_no = fields.Char()
    passing_year = fields.Integer()
    total_marks = fields.Float()
    obtained_marks = fields.Float()
    percentage = fields.Float(compute='_compute_percentage', store=True, readonly=False, digits=(16, 2),
                              help='Computed from marks; enter manually for CGPA / O-Level equivalence.')
    grade = fields.Char(string='Grade / Division')

    @api.depends('total_marks', 'obtained_marks')
    def _compute_percentage(self):
        for rec in self:
            if rec.total_marks:
                rec.percentage = rec.obtained_marks / rec.total_marks * 100.0
