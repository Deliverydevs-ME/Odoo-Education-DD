from odoo import models


class EduMgmtFeeBatch(models.Model):
    _inherit = 'edu.mgmt.fee.batch'

    def _edu_mgmt_extra_fee_lines(self, enrollment, structure):
        lines = super()._edu_mgmt_extra_fee_lines(enrollment, structure)
        head = self.env.ref('edu_mgmt_fees.fee_head_transport', raise_if_not_found=False)
        if not head:
            return lines
        months = self._billing_months(structure)
        allocations = enrollment.student_id.edu_mgmt_transport_ids.filtered(
            lambda a: a._is_billable(self.issue_date, self.issue_date))
        for alloc in allocations:
            lines.append({
                'head': head,
                'amount': alloc.monthly_fee * months,
                'label': f'{head.name} - {alloc.route_id.name} ({self.period_label})',
            })
        return lines
