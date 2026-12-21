from odoo import fields, models


class EduMgmtExamType(models.Model):
    _name = 'edu.mgmt.exam.type'
    _description = 'Exam Type'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char()
    sequence = fields.Integer(default=10)
    is_final = fields.Boolean(
        string='Counts in CGPA / Final Result',
        help='Final term or semester final: included in the CGPA and the student transcript.')
    active = fields.Boolean(default=True)
