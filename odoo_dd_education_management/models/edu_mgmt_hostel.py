from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EduMgmtHostel(models.Model):
    _name = 'edu.mgmt.hostel'
    _description = 'Hostel'
    _inherit = ['mail.thread']
    _order = 'name'

    name = fields.Char(required=True, tracking=True, help='e.g. Iqbal Hall (Boys), Fatima Jinnah Hall (Girls)')
    code = fields.Char()
    hostel_type = fields.Selection([('boys', 'Boys'), ('girls', 'Girls'), ('staff', 'Staff')],
                                   default='boys', required=True)
    campus_id = fields.Many2one('edu.mgmt.campus')
    warden_id = fields.Many2one('hr.employee', string='Warden')
    phone = fields.Char()
    mess_fee = fields.Monetary(string='Monthly Mess Charges', currency_field='currency_id',
                               help='Charged to students who opt for the mess.')
    currency_id = fields.Many2one(related='company_id.currency_id')
    room_ids = fields.One2many('edu.mgmt.hostel.room', 'hostel_id', string='Rooms')
    capacity = fields.Integer(compute='_compute_occupancy', string='Beds')
    occupied = fields.Integer(compute='_compute_occupancy')
    available = fields.Integer(compute='_compute_occupancy')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    @api.depends('room_ids.capacity', 'room_ids.occupied')
    def _compute_occupancy(self):
        for hostel in self:
            hostel.capacity = sum(hostel.room_ids.mapped('capacity'))
            hostel.occupied = sum(hostel.room_ids.mapped('occupied'))
            hostel.available = hostel.capacity - hostel.occupied


class EduMgmtHostelRoom(models.Model):
    _name = 'edu.mgmt.hostel.room'
    _description = 'Hostel Room'
    _order = 'hostel_id, name'

    name = fields.Char(string='Room No.', required=True)
    hostel_id = fields.Many2one('edu.mgmt.hostel', required=True, ondelete='cascade', index=True)
    floor = fields.Char()
    room_type = fields.Selection([('single', 'Single'), ('double', 'Double'), ('triple', 'Triple'),
                                  ('dorm', 'Dormitory')], default='double', required=True)
    capacity = fields.Integer(string='Beds', required=True, default=2)
    monthly_rent = fields.Monetary(currency_field='currency_id')
    currency_id = fields.Many2one(related='hostel_id.currency_id')
    has_ac = fields.Boolean(string='Air Conditioned')
    has_attached_bath = fields.Boolean(string='Attached Bath')
    allocation_ids = fields.One2many('edu.mgmt.hostel.allocation', 'room_id')
    occupied = fields.Integer(compute='_compute_occupied')
    available = fields.Integer(compute='_compute_occupied')

    _sql_constraints = [
        ('hostel_room_uniq', 'unique(hostel_id, name)', 'Room numbers must be unique per hostel.'),
    ]

    @api.depends('allocation_ids.state', 'capacity')
    def _compute_occupied(self):
        for room in self:
            room.occupied = len(room.allocation_ids.filtered(lambda a: a.state == 'active'))
            room.available = room.capacity - room.occupied

    @api.depends('name', 'hostel_id.name')
    def _compute_display_name(self):
        for room in self:
            room.display_name = f'{room.hostel_id.name} / {room.name}'


class EduMgmtHostelAllocation(models.Model):
    _name = 'edu.mgmt.hostel.allocation'
    _description = 'Hostel Allocation'
    _inherit = ['mail.thread']
    _order = 'state, room_id, id'

    student_id = fields.Many2one('edu.mgmt.student', required=True, index=True, tracking=True)
    section_id = fields.Many2one(related='student_id.section_id', store=True)
    room_id = fields.Many2one('edu.mgmt.hostel.room', required=True, tracking=True)
    hostel_id = fields.Many2one(related='room_id.hostel_id', store=True)
    bed_no = fields.Char()
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date()
    with_mess = fields.Boolean(string='Mess', default=True)
    monthly_rent = fields.Monetary(compute='_compute_charges', store=True, readonly=False, currency_field='currency_id')
    monthly_mess = fields.Monetary(compute='_compute_charges', store=True, readonly=False, currency_field='currency_id')
    currency_id = fields.Many2one(related='room_id.currency_id')
    state = fields.Selection([('draft', 'Draft'), ('active', 'Resident'), ('vacated', 'Vacated')],
                             default='draft', required=True, tracking=True)
    local_guardian = fields.Char(help='Local guardian name and phone (for students from other cities).')
    company_id = fields.Many2one(related='hostel_id.company_id', store=True)

    @api.depends('room_id.monthly_rent', 'room_id.hostel_id.mess_fee', 'with_mess')
    def _compute_charges(self):
        for rec in self:
            rec.monthly_rent = rec.room_id.monthly_rent
            rec.monthly_mess = rec.room_id.hostel_id.mess_fee if rec.with_mess else 0.0

    @api.depends('student_id', 'room_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.student_id.name or ""} - {rec.room_id.display_name or ""}'

    @api.constrains('state', 'student_id', 'room_id')
    def _check_allocation(self):
        for rec in self.filtered(lambda r: r.state == 'active'):
            hostel_type = rec.room_id.hostel_id.hostel_type
            gender = rec.student_id.gender
            if (hostel_type == 'boys' and gender == 'female') or (hostel_type == 'girls' and gender == 'male'):
                raise ValidationError(self.env._(
                    '%(student)s cannot be allotted a room in %(hostel)s.',
                    student=rec.student_id.name, hostel=rec.room_id.hostel_id.name))
            if self.search_count([('student_id', '=', rec.student_id.id), ('state', '=', 'active'),
                                  ('id', '!=', rec.id)]):
                raise ValidationError(self.env._('%s is already a hostel resident.', rec.student_id.name))
            if rec.room_id.occupied > rec.room_id.capacity:
                raise ValidationError(self.env._('Room %s is full.', rec.room_id.display_name))

    def action_allot(self):
        self.write({'state': 'active'})

    def action_vacate(self):
        self.write({'state': 'vacated', 'date_to': fields.Date.context_today(self)})

    def _is_billable(self, date_from, date_to):
        self.ensure_one()
        if self.state == 'draft':
            return False
        return self.date_from <= date_to and (not self.date_to or self.date_to >= date_from)


class EduMgmtStudent(models.Model):
    _inherit = 'edu.mgmt.student'

    edu_mgmt_hostel_ids = fields.One2many('edu.mgmt.hostel.allocation', 'student_id', string='Hostel')
    edu_mgmt_hostel_room_id = fields.Many2one('edu.mgmt.hostel.room', string='Hostel Room',
                                            compute='_compute_edu_mgmt_hostel_room')

    @api.depends('edu_mgmt_hostel_ids.state')
    def _compute_edu_mgmt_hostel_room(self):
        for student in self:
            student.edu_mgmt_hostel_room_id = student.edu_mgmt_hostel_ids.filtered(lambda a: a.state == 'active')[:1].room_id
