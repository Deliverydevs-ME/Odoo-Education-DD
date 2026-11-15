from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero

from .edu_mgmt_fee_structure import PERIODS_PER_YEAR


class EduMgmtFeeBatch(models.Model):
    _name = 'edu.mgmt.fee.batch'
    _description = 'Fee Challan Generation Batch'
    _inherit = ['mail.thread']
    _order = 'issue_date desc, id desc'

    name = fields.Char(required=True, tracking=True, help='e.g. Fee November 2026, Fall 2026 Semester Fee')
    academic_year_id = fields.Many2one(
        'edu.mgmt.academic.year', required=True,
        default=lambda self: self.env['edu.mgmt.academic.year']._get_current())
    period_label = fields.Char(string='Fee Period', required=True, help='Printed on the challan, e.g. Nov-2026')
    issue_date = fields.Date(required=True, default=fields.Date.context_today)
    due_date = fields.Date(required=True)
    section_ids = fields.Many2many(
        'edu.mgmt.section', string='Sections',
        domain="[('academic_year_id', '=', academic_year_id)]")
    class_ids = fields.Many2many(
        'edu.mgmt.class', string='Classes',
        help='Generate for all sections of these classes in the academic year.')
    structure_id = fields.Many2one(
        'edu.mgmt.fee.structure', string='Force Fee Structure',
        help='Leave empty to pick the matching structure per student automatically.')
    late_fee_amount = fields.Monetary(string='Late Payment Fine', help='Charged once after the due date.')
    auto_post = fields.Boolean(string='Post Challans', default=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Generated'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True)
    move_ids = fields.One2many('account.move', 'edu_mgmt_fee_batch_id', string='Challans')
    challan_count = fields.Integer(compute='_compute_totals')
    amount_total = fields.Monetary(compute='_compute_totals')
    amount_due = fields.Monetary(compute='_compute_totals', string='Outstanding')
    skipped_note = fields.Text(readonly=True, copy=False)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')

    @api.depends('move_ids.amount_total', 'move_ids.amount_residual', 'move_ids.state', 'move_ids.payment_state')
    def _compute_totals(self):
        for batch in self:
            moves = batch.move_ids.filtered(lambda m: m.state != 'cancel' and not m.edu_mgmt_is_late_fee)
            batch.challan_count = len(moves)
            batch.amount_total = sum(moves.mapped('amount_total'))
            batch.amount_due = moves._edu_mgmt_outstanding()

    def _get_enrollments(self):
        self.ensure_one()
        sections = self.section_ids
        if self.class_ids:
            sections |= self.env['edu.mgmt.section'].search([
                ('class_id', 'in', self.class_ids.ids),
                ('academic_year_id', '=', self.academic_year_id.id)])
        if not sections:
            raise UserError(self.env._('Select at least one section or class.'))
        return self.env['edu.mgmt.enrollment'].search([
            ('section_id', 'in', sections.ids), ('state', '=', 'enrolled')])

    # ------------------------------------------------------------------
    # Challan computation
    # ------------------------------------------------------------------
    def _already_charged_heads(self, student, structure):
        """Heads already billed to the student (for 'once' and 'session' lines)."""
        Move = self.env['account.move']
        domain = [('edu_mgmt_student_id', '=', student.id), ('state', '!=', 'cancel'),
                  ('edu_mgmt_is_fee_challan', '=', True)]
        all_products = Move.search(domain).invoice_line_ids.product_id
        session_products = Move.search(
            domain + [('edu_mgmt_fee_batch_id.academic_year_id', '=', self.academic_year_id.id)]
        ).invoice_line_ids.product_id
        return all_products, session_products

    def _get_concessions(self, student):
        manual = student.edu_mgmt_concession_ids.filtered(lambda c: c._is_valid_on(self.issue_date))
        result = [(c.type_id, c.value) for c in manual]
        auto_types = self.env['edu.mgmt.fee.concession.type'].search([
            ('auto_rule', '!=', 'none'), ('company_id', 'in', (False, self.company_id.id))])
        for ctype in auto_types:
            if ctype not in manual.type_id and ctype._applies_automatically(student):
                result.append((ctype, ctype.value))
        return result

    def _get_236i_tax(self, student, structure):
        company = self.company_id
        if not company.edu_mgmt_236i_enabled:
            return self.env['account.tax']
        threshold = company.edu_mgmt_236i_threshold
        if float_compare(structure._annual_taxable_amount(), threshold, precision_digits=2) <= 0:
            return self.env['account.tax']
        if student.primary_guardian_id.is_tax_filer:
            return company.edu_mgmt_236i_tax_id
        return company.edu_mgmt_236i_tax_nonfiler_id or company.edu_mgmt_236i_tax_id

    def _billing_months(self, structure):
        """Number of months covered by one challan of this structure (monthly = 1, semester = 6 ...)."""
        return 12 // PERIODS_PER_YEAR[structure.billing_cycle]

    def _edu_mgmt_extra_fee_lines(self, enrollment, structure):
        """Hook for other modules (transport, hostel ...) to add fees to the challan.

        :return: list of dicts {'head': edu.mgmt.fee.head, 'amount': float, 'label': str}
        """
        return []

    def _prepare_challan_lines(self, enrollment, structure):
        student = enrollment.student_id
        all_charged, session_charged = self._already_charged_heads(student, structure)
        tax = self._get_236i_tax(student, structure)
        concession_product = self.env.ref('edu_mgmt_fees.product_fee_concession')
        charges = []
        for sline in structure.line_ids:
            product = sline.head_id.product_id
            if sline.charge_on == 'once' and product in all_charged:
                continue
            if sline.charge_on == 'session' and product in session_charged:
                continue
            charges.append({'head': sline.head_id, 'amount': sline.amount,
                            'label': f'{sline.head_id.name} ({self.period_label})'})
        charges += self._edu_mgmt_extra_fee_lines(enrollment, structure)
        lines = []
        fee_lines = []
        for charge in charges:
            head, amount = charge['head'], charge['amount']
            if float_is_zero(amount, precision_digits=2):
                continue
            taxes = tax if head.is_236i_taxable else self.env['account.tax']
            fee_lines.append((head, amount, taxes))
            lines.append({
                'product_id': head.product_id.id,
                'name': charge['label'],
                'quantity': 1.0,
                'price_unit': amount,
                'tax_ids': [(6, 0, taxes.ids)],
            })
        for ctype, value in self._get_concessions(student):
            remaining_fixed = value if ctype.discount_type == 'fixed' else 0.0
            for head, line_amount, taxes in fee_lines:
                if not head.allow_concession or (ctype.head_ids and head not in ctype.head_ids):
                    continue
                if ctype.discount_type == 'percent':
                    amount = line_amount * min(value, 100.0) / 100.0
                else:
                    amount = min(remaining_fixed, line_amount)
                    remaining_fixed -= amount
                if float_is_zero(amount, precision_digits=2):
                    continue
                lines.append({
                    'product_id': concession_product.id,
                    'name': f'{ctype.name} - {head.name}',
                    'quantity': 1.0,
                    'price_unit': -amount,
                    'tax_ids': [(6, 0, taxes.ids)],
                })
        return lines

    def _prepare_challan_vals(self, enrollment, lines):
        student = enrollment.student_id
        journal = self.company_id._edu_mgmt_fee_journal()
        if not journal:
            raise UserError(self.env._('No sales journal found for fee challans.'))
        return {
            'move_type': 'out_invoice',
            'partner_id': student.partner_id.id,
            'journal_id': journal.id,
            'company_id': self.company_id.id,
            'invoice_date': self.issue_date,
            'invoice_date_due': self.due_date,
            'invoice_origin': self.name,
            'ref': f'{self.period_label} - {student.registration_no}',
            'edu_mgmt_student_id': student.id,
            'edu_mgmt_enrollment_id': enrollment.id,
            'edu_mgmt_fee_batch_id': self.id,
            'edu_mgmt_is_fee_challan': True,
            'invoice_line_ids': [(0, 0, line) for line in lines],
        }

    def action_generate(self):
        for batch in self:
            Move = self.env['account.move']
            existing_students = batch.move_ids.filtered(
                lambda m: m.state != 'cancel' and not m.edu_mgmt_is_late_fee).edu_mgmt_student_id
            skipped = []
            moves = Move
            for enrollment in batch._get_enrollments():
                student = enrollment.student_id
                if student in existing_students:
                    continue
                structure = batch.structure_id or self.env['edu.mgmt.fee.structure']._find_for_enrollment(enrollment)
                if not structure:
                    skipped.append(self.env._('%(student)s: no fee structure for %(class)s',
                                              student=student.display_name,
                                              **{'class': enrollment.class_id.display_name}))
                    continue
                lines = batch._prepare_challan_lines(enrollment, structure)
                if not lines:
                    skipped.append(self.env._('%s: nothing to charge', student.display_name))
                    continue
                moves |= Move.create(batch._prepare_challan_vals(enrollment, lines))
            if batch.auto_post and moves:
                moves.action_post()
            batch.write({'state': 'done', 'skipped_note': '\n'.join(skipped) or False})
            batch.message_post(body=self.env._('%s challans generated.', len(moves)))
        return True

    def action_cancel(self):
        for batch in self:
            paid = batch.move_ids.filtered(lambda m: m.payment_state in ('paid', 'in_payment', 'partial'))
            if paid:
                raise UserError(self.env._(
                    'Cannot cancel: %s challans already have payments.', len(paid)))
            batch.move_ids.filtered(lambda m: m.state == 'posted').button_draft()
            batch.move_ids.button_cancel()
        self.write({'state': 'cancelled'})

    def action_draft(self):
        self.write({'state': 'draft'})

    def action_view_challans(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('edu_mgmt_fees.action_edu_mgmt_fee_challans')
        action['domain'] = [('edu_mgmt_fee_batch_id', '=', self.id)]
        action['context'] = {'create': False}
        return action

    def action_print_challans(self):
        self.ensure_one()
        return self.env.ref('edu_mgmt_fees.action_report_fee_challan').report_action(
            self.move_ids.filtered(lambda m: m.state == 'posted' and not m.edu_mgmt_is_late_fee))
