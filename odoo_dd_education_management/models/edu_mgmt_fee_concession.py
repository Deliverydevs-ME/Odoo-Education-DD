from odoo import api, fields, models


class EduMgmtFeeConcessionType(models.Model):
    _name = 'edu.mgmt.fee.concession.type'
    _description = 'Concession / Scholarship Type'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    discount_type = fields.Selection([('percent', 'Percentage'), ('fixed', 'Fixed Amount')],
                                     required=True, default='percent')
    value = fields.Float(required=True, help='Percentage (e.g. 25) or fixed amount per challan.')
    head_ids = fields.Many2many('edu.mgmt.fee.head', string='Applies On',
                                help='Leave empty to apply on all heads that allow concessions.')
    auto_rule = fields.Selection([
        ('none', 'Manual (assigned per student)'),
        ('sibling', 'Siblings (automatic)'),
        ('hafiz', 'Hafiz-e-Quran (automatic)'),
        ('orphan', 'Orphan (automatic)'),
        ('staff_child', 'Staff Child (automatic)'),
        ('disabled', 'Special Person (automatic)'),
    ], required=True, default='none')
    sibling_rank = fields.Integer(
        default=2, help='Applies from this child onwards, ordered by registration date '
                        '(2 = second child and younger).')
    is_scholarship = fields.Boolean(help='Funded scholarship (e.g. PEEF, Ehsaas, HEC need-based).')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    def _applies_automatically(self, student):
        self.ensure_one()
        rule = self.auto_rule
        if rule == 'hafiz':
            return student.is_hafiz
        if rule == 'orphan':
            return student.is_orphan
        if rule == 'staff_child':
            return student.is_staff_child
        if rule == 'disabled':
            return student.is_disabled
        if rule == 'sibling':
            family = (student | student.sibling_ids).filtered(lambda s: s.state == 'active')
            ordered = family.sorted(lambda s: (s.admission_date or fields.Date.today(), s.id))
            rank = list(ordered.ids).index(student.id) + 1 if student.id in ordered.ids else 1
            return rank >= self.sibling_rank
        return False


class EduMgmtStudentConcession(models.Model):
    _name = 'edu.mgmt.student.concession'
    _description = 'Student Concession'
    _order = 'student_id, id'

    student_id = fields.Many2one('edu.mgmt.student', required=True, ondelete='cascade', index=True)
    type_id = fields.Many2one('edu.mgmt.fee.concession.type', string='Concession', required=True)
    discount_type = fields.Selection(related='type_id.discount_type')
    value = fields.Float(compute='_compute_value', store=True, readonly=False)
    date_from = fields.Date()
    date_to = fields.Date()
    reason = fields.Char()
    approved_by_id = fields.Many2one('res.users', default=lambda self: self.env.user)
    active = fields.Boolean(default=True)

    @api.depends('type_id')
    def _compute_value(self):
        for rec in self:
            rec.value = rec.type_id.value

    def _is_valid_on(self, date):
        self.ensure_one()
        return (not self.date_from or self.date_from <= date) and (not self.date_to or self.date_to >= date)
