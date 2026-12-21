from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

# applications in these states compete for seats when a merit list is generated
COMPETING_STATES = ('verified', 'selected', 'waitlisted')


class EduMgmtAdmissionRegister(models.Model):
    _name = 'edu.mgmt.admission.register'
    _description = 'Admission Campaign'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, id desc'

    name = fields.Char(required=True, tracking=True, help='e.g. Admissions Fall 2026 - BS Computer Science')
    academic_year_id = fields.Many2one(
        'edu.mgmt.academic.year', required=True, tracking=True,
        default=lambda self: self.env['edu.mgmt.academic.year']._get_current())
    program_id = fields.Many2one('edu.mgmt.program', required=True, tracking=True)
    class_id = fields.Many2one(
        'edu.mgmt.class', string='Admission In Class', required=True,
        domain="[('program_id', '=', program_id)]")
    campus_id = fields.Many2one('edu.mgmt.campus')
    shift = fields.Selection([('morning', 'Morning'), ('evening', 'Evening'), ('weekend', 'Weekend')],
                             default='morning')
    date_start = fields.Date(string='Applications From', required=True, default=fields.Date.context_today)
    date_end = fields.Date(string='Last Date', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('open', 'Open'),
        ('closed', 'Closed'),
        ('merit', 'Merit Lists'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    application_fee = fields.Monetary(help='Prospectus / application processing fee.')

    # Eligibility & merit formula
    min_percentage = fields.Float(
        string='Minimum Eligibility %',
        help='Minimum percentage in the last qualification, e.g. 45% (HEC) or 60% (medical).')
    weight_ssc = fields.Float(string='SSC / Matric Weight %')
    weight_hssc = fields.Float(string='HSSC / Intermediate Weight %')
    weight_test = fields.Float(string='Entry Test Weight %', default=100.0)
    weight_interview = fields.Float(string='Interview Weight %')
    hafiz_bonus = fields.Float(
        string='Hafiz-e-Quran Bonus %',
        help='Percentage points added to the aggregate of Hafiz-e-Quran applicants.')
    test_required = fields.Boolean(string='Entry Test', default=True)
    test_date = fields.Datetime()
    test_venue = fields.Char()
    test_total_marks = fields.Float(default=100.0)
    interview_required = fields.Boolean(string='Interview')
    interview_total_marks = fields.Float(default=50.0)

    quota_ids = fields.One2many('edu.mgmt.admission.quota', 'register_id', string='Seats & Quotas', copy=True)
    total_seats = fields.Integer(compute='_compute_seats', store=True)
    application_ids = fields.One2many('edu.mgmt.admission.application', 'register_id')
    application_count = fields.Integer(compute='_compute_counts')
    admitted_count = fields.Integer(compute='_compute_counts')
    merit_list_no = fields.Integer(string='Merit Lists Published', readonly=True, copy=False)
    note = fields.Html(string='Instructions / Prospectus Notes')

    @api.depends('quota_ids.seats')
    def _compute_seats(self):
        for reg in self:
            reg.total_seats = sum(reg.quota_ids.mapped('seats'))

    @api.depends('application_ids.state')
    def _compute_counts(self):
        for reg in self:
            reg.application_count = len(reg.application_ids)
            reg.admitted_count = len(reg.application_ids.filtered(lambda a: a.state == 'admitted'))

    @api.constrains('weight_ssc', 'weight_hssc', 'weight_test', 'weight_interview')
    def _check_weights(self):
        for reg in self:
            total = reg.weight_ssc + reg.weight_hssc + reg.weight_test + reg.weight_interview
            if total and abs(total - 100.0) > 0.01:
                raise ValidationError(self.env._(
                    'Merit formula weights must add up to 100%% (currently %s%%).', round(total, 2)))

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for reg in self:
            if reg.date_end < reg.date_start:
                raise ValidationError(self.env._('The last date cannot be before the start date.'))

    def action_open(self):
        for reg in self:
            if not reg.quota_ids:
                raise UserError(self.env._('Define at least one seat quota before opening admissions.'))
        self.write({'state': 'open'})

    def action_close(self):
        self.write({'state': 'closed'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_draft(self):
        self.write({'state': 'draft'})

    def _get_quota(self, category):
        self.ensure_one()
        return self.quota_ids.filtered(lambda q: q.category_id == category)[:1]

    def _open_merit_quota(self):
        self.ensure_one()
        return self.quota_ids.filtered('is_open_merit')[:1]

    def action_generate_merit_list(self):
        """Allocate seats quota-wise by aggregate.

        Reserved quotas are filled first from applicants of that category, then open merit
        seats are filled from everybody left (reserved-category applicants compete there too).
        Already admitted applicants keep their seats.
        """
        for reg in self:
            competing = reg.application_ids.filtered(
                lambda a: a.state in COMPETING_STATES and a.is_eligible)
            if not competing:
                raise UserError(self.env._('There are no verified, eligible applications to rank.'))
            ranked = competing.sorted(lambda a: (
                -a.aggregate, -a.hssc_percentage, -a.ssc_percentage,
                a.date_of_birth or fields.Date.today(), a.id))
            for position, app in enumerate(ranked, start=1):
                app.merit_position = position
            admitted = reg.application_ids.filtered(lambda a: a.state == 'admitted')
            remaining_seats = {
                q.id: q.seats - len(admitted.filtered(lambda a, q=q: a.allotted_quota_id == q))
                for q in reg.quota_ids}
            selected = self.env['edu.mgmt.admission.application']
            allotment = {}
            open_quota = reg._open_merit_quota()
            for quota in reg.quota_ids.filtered(lambda q: not q.is_open_merit).sorted('sequence'):
                for app in ranked.filtered(lambda a, q=quota: a.category_id == q.category_id):
                    if remaining_seats[quota.id] <= 0:
                        break
                    if app not in selected:
                        selected |= app
                        allotment[app.id] = quota
                        remaining_seats[quota.id] -= 1
            if open_quota:
                for app in ranked:
                    if remaining_seats[open_quota.id] <= 0:
                        break
                    if app not in selected:
                        selected |= app
                        allotment[app.id] = open_quota
                        remaining_seats[open_quota.id] -= 1
            reg.merit_list_no += 1
            for app in ranked:
                if app in selected:
                    newly = app.state != 'selected'
                    app.write({
                        'state': 'selected',
                        'allotted_quota_id': allotment[app.id].id,
                        'merit_list_no': reg.merit_list_no if newly else app.merit_list_no,
                    })
                else:
                    app.write({'state': 'waitlisted', 'allotted_quota_id': False})
            reg.state = 'merit'
        return True

    def action_view_applications(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Applications'),
            'res_model': 'edu.mgmt.admission.application',
            'view_mode': 'list,kanban,form',
            'domain': [('register_id', '=', self.id)],
            'context': {'default_register_id': self.id},
        }


class EduMgmtAdmissionQuota(models.Model):
    _name = 'edu.mgmt.admission.quota'
    _description = 'Admission Seat Quota'
    _order = 'register_id, sequence, id'

    sequence = fields.Integer(default=10)
    register_id = fields.Many2one('edu.mgmt.admission.register', required=True, ondelete='cascade', index=True)
    category_id = fields.Many2one('edu.mgmt.student.category', string='Quota', required=True)
    is_open_merit = fields.Boolean(
        string='Open Merit', help='Seats open to all applicants regardless of their category.')
    seats = fields.Integer(required=True, default=1)
    selected_count = fields.Integer(compute='_compute_stats', string='Selected')
    admitted_count = fields.Integer(compute='_compute_stats', string='Admitted')
    closing_merit = fields.Float(compute='_compute_stats', string='Closing Merit %', digits=(16, 3))

    _sql_constraints = [
        ('register_category_uniq', 'unique(register_id, category_id)', 'Each quota can only be defined once per campaign.'),
    ]

    @api.depends('register_id.application_ids.state', 'register_id.application_ids.allotted_quota_id')
    def _compute_stats(self):
        for quota in self:
            apps = quota.register_id.application_ids.filtered(
                lambda a, q=quota: a.allotted_quota_id == q and a.state in ('selected', 'admitted'))
            quota.selected_count = len(apps.filtered(lambda a: a.state == 'selected'))
            quota.admitted_count = len(apps.filtered(lambda a: a.state == 'admitted'))
            quota.closing_merit = min(apps.mapped('aggregate')) if apps else 0.0
