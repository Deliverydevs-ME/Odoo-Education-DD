from odoo import api, fields, models


class EduMgmtDepartment(models.Model):
    _name = 'edu.mgmt.department'
    _description = 'Faculty / Department'
    _parent_store = True
    _order = 'complete_name'
    _rec_name = 'complete_name'

    name = fields.Char(required=True)
    code = fields.Char()
    is_faculty = fields.Boolean(string='Is a Faculty / School',
                                help='Top level grouping, e.g. Faculty of Engineering.')
    parent_id = fields.Many2one('edu.mgmt.department', string='Faculty', index=True, ondelete='restrict')
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('edu.mgmt.department', 'parent_id', string='Departments')
    complete_name = fields.Char(compute='_compute_complete_name', store=True, recursive=True)
    head_id = fields.Many2one('hr.employee', string='Head / Dean / HOD')
    campus_id = fields.Many2one('edu.mgmt.campus')
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for dept in self:
            dept.complete_name = (
                f'{dept.parent_id.complete_name} / {dept.name}' if dept.parent_id else dept.name)
