from odoo import fields, models


class EduMgmtStudentCategory(models.Model):
    _name = 'edu.mgmt.student.category'
    _description = 'Student Category / Quota'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char()
    sequence = fields.Integer(default=10)
    description = fields.Text()
    active = fields.Boolean(default=True)
