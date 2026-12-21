from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.odoo_dd_education_management.models.utils import check_cnic, normalize_cnic


class EduMgmtTransportVehicle(models.Model):
    _name = 'edu.mgmt.transport.vehicle'
    _description = 'School Vehicle'
    _inherit = ['mail.thread']
    _order = 'name'

    name = fields.Char(string='Registration No.', required=True, tracking=True, help='e.g. LEA-1234')
    vehicle_type = fields.Selection([('van', 'Van / Hiace'), ('coaster', 'Coaster'), ('bus', 'Bus'),
                                     ('car', 'Car'), ('rickshaw', 'Rickshaw')], default='van', required=True)
    model = fields.Char(string='Make / Model')
    capacity = fields.Integer(required=True, default=14)
    driver_name = fields.Char(tracking=True)
    driver_phone = fields.Char()
    driver_cnic = fields.Char(string='Driver CNIC')
    driver_license = fields.Char(string='Driving Licence No.')
    conductor_name = fields.Char(string='Conductor / Attendant')
    conductor_phone = fields.Char()
    fitness_expiry = fields.Date(string='Fitness Certificate Expiry')
    route_permit_expiry = fields.Date()
    insurance_expiry = fields.Date()
    is_owned = fields.Boolean(string='Owned by Institution', default=True,
                              help='Untick for contracted / private van operators.')
    route_ids = fields.One2many('edu.mgmt.transport.route', 'vehicle_id')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('name_uniq', 'unique(name, company_id)', 'This vehicle is already registered.'),
    ]

    @api.constrains('driver_cnic')
    def _check_cnic(self):
        for rec in self:
            check_cnic(self.env, rec.driver_cnic, self.env._('Driver CNIC'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('driver_cnic'):
                vals['driver_cnic'] = normalize_cnic(vals['driver_cnic'])
        return super().create(vals_list)


class EduMgmtTransportRoute(models.Model):
    _name = 'edu.mgmt.transport.route'
    _description = 'Transport Route'
    _inherit = ['mail.thread']
    _order = 'name'

    name = fields.Char(required=True, tracking=True, help='e.g. Route 3 - Johar Town / Township')
    code = fields.Char()
    vehicle_id = fields.Many2one('edu.mgmt.transport.vehicle', tracking=True)
    capacity = fields.Integer(related='vehicle_id.capacity')
    campus_id = fields.Many2one('edu.mgmt.campus')
    shift = fields.Selection([('morning', 'Morning'), ('evening', 'Evening')], default='morning')
    monthly_fee = fields.Monetary(currency_field='currency_id', tracking=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    stop_ids = fields.One2many('edu.mgmt.transport.stop', 'route_id', string='Stops', copy=True)
    allocation_ids = fields.One2many('edu.mgmt.transport.allocation', 'route_id')
    student_count = fields.Integer(compute='_compute_occupancy')
    seats_available = fields.Integer(compute='_compute_occupancy')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    @api.depends('allocation_ids.state', 'vehicle_id.capacity')
    def _compute_occupancy(self):
        for route in self:
            route.student_count = len(route.allocation_ids.filtered(lambda a: a.state == 'active'))
            route.seats_available = route.capacity - route.student_count

    def action_view_students(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Students on %s', self.name),
            'res_model': 'edu.mgmt.transport.allocation', 'view_mode': 'list,form',
            'domain': [('route_id', '=', self.id)], 'context': {'default_route_id': self.id},
        }


class EduMgmtTransportStop(models.Model):
    _name = 'edu.mgmt.transport.stop'
    _description = 'Route Stop'
    _order = 'route_id, sequence, id'

    route_id = fields.Many2one('edu.mgmt.transport.route', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True, help='e.g. Barkat Market, Gate 2')
    landmark = fields.Char()
    pickup_time = fields.Float()
    drop_time = fields.Float()
    fee = fields.Monetary(currency_field='currency_id', help='Leave 0 to use the route fee.')
    currency_id = fields.Many2one(related='route_id.currency_id')


class EduMgmtTransportAllocation(models.Model):
    _name = 'edu.mgmt.transport.allocation'
    _description = 'Student Transport Allocation'
    _inherit = ['mail.thread']
    _order = 'state, route_id, id'

    student_id = fields.Many2one('edu.mgmt.student', required=True, index=True, tracking=True)
    section_id = fields.Many2one(related='student_id.section_id', store=True)
    route_id = fields.Many2one('edu.mgmt.transport.route', required=True, tracking=True)
    stop_id = fields.Many2one('edu.mgmt.transport.stop', domain="[('route_id', '=', route_id)]")
    trip_type = fields.Selection([('both', 'Pick & Drop'), ('pickup', 'Pick-up Only'), ('drop', 'Drop Only')],
                                 default='both', required=True)
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date()
    monthly_fee = fields.Monetary(compute='_compute_monthly_fee', store=True, readonly=False,
                                  currency_field='currency_id', tracking=True,
                                  help='One-way trips are charged 60% of the fee by default.')
    currency_id = fields.Many2one(related='route_id.currency_id')
    state = fields.Selection([('draft', 'Draft'), ('active', 'Active'), ('stopped', 'Stopped')],
                             default='draft', required=True, tracking=True)
    guardian_phone = fields.Char(related='student_id.primary_guardian_id.phone', string='Guardian Phone')
    company_id = fields.Many2one(related='route_id.company_id', store=True)

    @api.depends('route_id.monthly_fee', 'stop_id.fee', 'trip_type')
    def _compute_monthly_fee(self):
        for rec in self:
            fee = rec.stop_id.fee or rec.route_id.monthly_fee
            rec.monthly_fee = fee if rec.trip_type == 'both' else round(fee * 0.6)

    @api.depends('student_id', 'route_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.student_id.name or ""} - {rec.route_id.name or ""}'

    @api.constrains('state', 'student_id', 'route_id')
    def _check_active(self):
        for rec in self.filtered(lambda r: r.state == 'active'):
            if self.search_count([('student_id', '=', rec.student_id.id), ('state', '=', 'active'),
                                  ('id', '!=', rec.id)]):
                raise ValidationError(self.env._('%s already has an active transport allocation.', rec.student_id.name))
            if rec.route_id.capacity and rec.route_id.student_count > rec.route_id.capacity:
                raise ValidationError(self.env._(
                    '%(route)s is full (%(cap)s seats).', route=rec.route_id.name, cap=rec.route_id.capacity))

    def action_activate(self):
        self.write({'state': 'active'})

    def action_stop(self):
        self.write({'state': 'stopped', 'date_to': fields.Date.context_today(self)})

    def _is_billable(self, date_from, date_to):
        """Active (or stopped within the period) during [date_from, date_to]."""
        self.ensure_one()
        if self.state == 'draft':
            return False
        return self.date_from <= date_to and (not self.date_to or self.date_to >= date_from)


class EduMgmtStudent(models.Model):
    _inherit = 'edu.mgmt.student'

    edu_mgmt_transport_ids = fields.One2many('edu.mgmt.transport.allocation', 'student_id', string='Transport')
    edu_mgmt_route_id = fields.Many2one('edu.mgmt.transport.route', string='Transport Route',
                                      compute='_compute_edu_mgmt_route')
    edu_mgmt_stop_id = fields.Many2one('edu.mgmt.transport.stop', string='Stop', compute='_compute_edu_mgmt_route')

    @api.depends('edu_mgmt_transport_ids.state')
    def _compute_edu_mgmt_route(self):
        for student in self:
            active = student.edu_mgmt_transport_ids.filtered(lambda a: a.state == 'active')[:1]
            student.edu_mgmt_route_id = active.route_id
            student.edu_mgmt_stop_id = active.stop_id
