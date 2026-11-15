from odoo import api, fields, models


class EduMgmtStudent(models.Model):
    _inherit = 'edu.mgmt.student'

    edu_mgmt_concession_ids = fields.One2many('edu.mgmt.student.concession', 'student_id', string='Concessions')
    edu_mgmt_challan_ids = fields.One2many('account.move', 'edu_mgmt_student_id', string='Fee Challans')
    edu_mgmt_challan_count = fields.Integer(compute='_compute_edu_mgmt_fee')
    edu_mgmt_fee_due = fields.Monetary(string='Fee Outstanding', compute='_compute_edu_mgmt_fee',
                                     currency_field='edu_mgmt_currency_id')
    edu_mgmt_currency_id = fields.Many2one('res.currency', compute='_compute_edu_mgmt_fee')

    @api.depends('edu_mgmt_challan_ids.amount_residual', 'edu_mgmt_challan_ids.state',
                 'edu_mgmt_challan_ids.payment_state')
    def _compute_edu_mgmt_fee(self):
        for student in self:
            student.edu_mgmt_challan_count = len(student.edu_mgmt_challan_ids.filtered(lambda m: m.state != 'cancel'))
            student.edu_mgmt_fee_due = student.edu_mgmt_challan_ids._edu_mgmt_outstanding()
            student.edu_mgmt_currency_id = self.env.company.currency_id

    def action_view_challans(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('edu_mgmt_fees.action_edu_mgmt_fee_challans')
        action['domain'] = [('edu_mgmt_student_id', '=', self.id)]
        action['context'] = {'create': False}
        return action

    def action_view_fee_ledger(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Fee Ledger - %s', self.name),
            'res_model': 'account.move.line',
            'view_mode': 'list',
            'domain': [('partner_id', '=', self.partner_id.id),
                       ('account_id.account_type', '=', 'asset_receivable'),
                       ('parent_state', '=', 'posted')],
            'context': {'search_default_group_by_move': 0},
        }
