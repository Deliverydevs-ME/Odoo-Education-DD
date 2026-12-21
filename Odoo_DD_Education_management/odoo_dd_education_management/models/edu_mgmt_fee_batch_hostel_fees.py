from odoo import models


class EduMgmtFeeBatch(models.Model):
    _inherit = 'edu.mgmt.fee.batch'

    def _edu_mgmt_extra_fee_lines(self, enrollment, structure):
        lines = super()._edu_mgmt_extra_fee_lines(enrollment, structure)
        rent_head = self.env.ref('edu_mgmt_hostel_fees.fee_head_hostel_rent', raise_if_not_found=False)
        mess_head = self.env.ref('edu_mgmt_hostel_fees.fee_head_mess', raise_if_not_found=False)
        months = self._billing_months(structure)
        allocations = enrollment.student_id.edu_mgmt_hostel_ids.filtered(
            lambda a: a._is_billable(self.issue_date, self.issue_date))
        for alloc in allocations:
            if rent_head and alloc.monthly_rent:
                lines.append({'head': rent_head, 'amount': alloc.monthly_rent * months,
                              'label': f'{rent_head.name} - {alloc.room_id.display_name} ({self.period_label})'})
            if mess_head and alloc.monthly_mess:
                lines.append({'head': mess_head, 'amount': alloc.monthly_mess * months,
                              'label': f'{mess_head.name} ({self.period_label})'})
        return lines
