from odoo import fields, models


class EduMgmtRoom(models.Model):
    _name = 'edu.mgmt.room'
    _description = 'Room / Lab / Hall'
    _order = 'campus_id, name'

    name = fields.Char(required=True)
    code = fields.Char()
    room_type = fields.Selection([
        ('classroom', 'Classroom'),
        ('lab', 'Laboratory'),
        ('computer_lab', 'Computer Lab'),
        ('hall', 'Examination Hall / Auditorium'),
        ('library', 'Library'),
        ('other', 'Other'),
    ], default='classroom', required=True)
    capacity = fields.Integer()
    campus_id = fields.Many2one('edu.mgmt.campus')
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
