from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EduMgmtGradingScale(models.Model):
    _name = 'edu.mgmt.grading.scale'
    _description = 'Grading Scale'
    _order = 'name'

    name = fields.Char(required=True, translate=True)
    scale_type = fields.Selection([('grade', 'Grades / Percentage'), ('gpa', 'GPA (Grade Points)')],
                                  required=True, default='grade')
    pass_percentage = fields.Float(required=True, default=33.0,
                                   help='Minimum percentage to pass a subject (33% boards, 50% HEC).')
    max_gpa = fields.Float(default=4.0)
    line_ids = fields.One2many('edu.mgmt.grading.scale.line', 'scale_id', string='Grades', copy=True)
    active = fields.Boolean(default=True)

    def _get_line(self, percentage):
        self.ensure_one()
        for line in self.line_ids.sorted('min_percentage', reverse=True):
            if percentage >= line.min_percentage - 1e-9:
                return line
        return self.line_ids.sorted('min_percentage')[:1]


class EduMgmtGradingScaleLine(models.Model):
    _name = 'edu.mgmt.grading.scale.line'
    _description = 'Grading Scale Line'
    _order = 'scale_id, min_percentage desc'

    scale_id = fields.Many2one('edu.mgmt.grading.scale', required=True, ondelete='cascade', index=True)
    min_percentage = fields.Float(string='From %', required=True)
    grade = fields.Char(required=True)
    grade_point = fields.Float(digits=(16, 2))
    remarks = fields.Char(translate=True, help='e.g. Outstanding, Excellent, Fail')
    is_fail = fields.Boolean(string='Fail Grade')

    @api.constrains('min_percentage')
    def _check_percentage(self):
        for line in self:
            if not 0 <= line.min_percentage <= 100:
                raise ValidationError(self.env._('Grade percentages must be between 0 and 100.'))
