from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    edu_mgmt_student_id = fields.Many2one('edu.mgmt.student', string='Student', index=True, copy=False)
    edu_mgmt_enrollment_id = fields.Many2one('edu.mgmt.enrollment', string='Enrollment', copy=False)
    edu_mgmt_section_id = fields.Many2one(related='edu_mgmt_enrollment_id.section_id', store=True, string='Section')
    edu_mgmt_class_id = fields.Many2one(related='edu_mgmt_enrollment_id.class_id', store=True, string='Class')
    edu_mgmt_fee_batch_id = fields.Many2one('edu.mgmt.fee.batch', string='Fee Batch', index=True, copy=False)
    edu_mgmt_period = fields.Char(related='edu_mgmt_fee_batch_id.period_label', string='Fee Period')
    edu_mgmt_is_fee_challan = fields.Boolean(string='Fee Challan', copy=False, index=True)
    edu_mgmt_is_late_fee = fields.Boolean(string='Late Fine', copy=False)
    edu_mgmt_late_fee_move_id = fields.Many2one('account.move', string='Late Fine Invoice', copy=False)
    edu_mgmt_late_fee_amount = fields.Monetary(related='edu_mgmt_fee_batch_id.late_fee_amount')
    edu_mgmt_consumer_no = fields.Char(
        string='Consumer No.', compute='_compute_edu_mgmt_consumer_no', store=True, index=True)
    edu_mgmt_arrears = fields.Monetary(string='Arrears', compute='_compute_edu_mgmt_payable')
    edu_mgmt_payable_within_due = fields.Monetary(string='Payable within Due Date',
                                                compute='_compute_edu_mgmt_payable')
    edu_mgmt_payable_after_due = fields.Monetary(string='Payable after Due Date',
                                               compute='_compute_edu_mgmt_payable')

    def _edu_mgmt_outstanding(self):
        """Amount still to be collected.

        With Odoo Accounting a registered payment can leave the invoice "In Payment" (residual unchanged
        until the bank statement is reconciled): for fee collection the student has paid.
        """
        return sum(move.amount_residual for move in self
                   if move.state == 'posted' and move.payment_state in ('not_paid', 'partial'))

    @api.depends('edu_mgmt_is_fee_challan', 'company_id.edu_mgmt_consumer_prefix')
    def _compute_edu_mgmt_consumer_no(self):
        for move in self:
            if move.edu_mgmt_is_fee_challan and move.id:
                prefix = move.company_id.edu_mgmt_consumer_prefix or ''
                move.edu_mgmt_consumer_no = f'{prefix}{move.id:010d}'
            else:
                move.edu_mgmt_consumer_no = False

    @api.depends('amount_residual', 'payment_state', 'edu_mgmt_student_id', 'edu_mgmt_late_fee_amount')
    def _compute_edu_mgmt_payable(self):
        for move in self:
            arrears = 0.0
            if move.edu_mgmt_student_id and move.id:
                older = self.search([
                    ('edu_mgmt_student_id', '=', move.edu_mgmt_student_id.id),
                    ('id', '!=', move.id),
                    ('move_type', '=', 'out_invoice'),
                    ('state', '=', 'posted'),
                    ('payment_state', 'in', ('not_paid', 'partial')),
                    ('invoice_date', '<=', move.invoice_date or fields.Date.today()),
                    ('id', '<', move.id),
                ])
                arrears = older._edu_mgmt_outstanding()
            current = move._edu_mgmt_outstanding() if move.state == 'posted' else move.amount_total
            move.edu_mgmt_arrears = arrears
            move.edu_mgmt_payable_within_due = current + arrears
            move.edu_mgmt_payable_after_due = current + arrears + (move.edu_mgmt_late_fee_amount or 0.0)

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        # consumer number depends on the id, recompute once it exists
        moves.filtered('edu_mgmt_is_fee_challan')._compute_edu_mgmt_consumer_no()
        return moves

    def _edu_mgmt_prepare_late_fee_vals(self):
        self.ensure_one()
        company = self.company_id
        product = company.edu_mgmt_late_fee_product_id or self.env.ref('edu_mgmt_fees.product_late_fee')
        today = fields.Date.context_today(self)
        return {
            'move_type': 'out_invoice',
            'partner_id': self.partner_id.id,
            'journal_id': self.journal_id.id,
            'company_id': company.id,
            'invoice_date': today,
            'invoice_date_due': today,
            'invoice_origin': self.name,
            'ref': self.env._('Late fine on %s', self.name),
            'edu_mgmt_student_id': self.edu_mgmt_student_id.id,
            'edu_mgmt_enrollment_id': self.edu_mgmt_enrollment_id.id,
            'edu_mgmt_fee_batch_id': self.edu_mgmt_fee_batch_id.id,
            'edu_mgmt_is_late_fee': True,
            'invoice_line_ids': [(0, 0, {
                'product_id': product.id,
                'name': self.env._('Late payment fine - %s', self.edu_mgmt_period or self.name),
                'quantity': 1.0,
                'price_unit': self.edu_mgmt_late_fee_amount,
                'tax_ids': [(5, 0, 0)],
            })],
        }

    def _edu_mgmt_apply_late_fee(self):
        fines = self.env['account.move']
        for move in self:
            if move.edu_mgmt_late_fee_move_id or not move.edu_mgmt_late_fee_amount:
                continue
            fine = self.create(move._edu_mgmt_prepare_late_fee_vals())
            fine.action_post()
            move.edu_mgmt_late_fee_move_id = fine
            fines |= fine
        return fines

    @api.model
    def _cron_edu_mgmt_late_fee(self):
        overdue = self.search([
            ('edu_mgmt_is_fee_challan', '=', True),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ('not_paid', 'partial')),
            ('invoice_date_due', '<', fields.Date.context_today(self)),
            ('edu_mgmt_late_fee_move_id', '=', False),
            ('edu_mgmt_fee_batch_id.late_fee_amount', '>', 0),
        ])
        return overdue._edu_mgmt_apply_late_fee()
