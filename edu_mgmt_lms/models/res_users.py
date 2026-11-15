from odoo import models


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _edu_mgmt_portal_students(self):
        """Students visible to this portal user: the student himself and / or children of a guardian."""
        self.ensure_one()
        Student = self.env['edu.mgmt.student'].sudo()
        partner = self.partner_id
        students = Student.search([('partner_id', '=', partner.id)])
        guardians = self.env['edu.mgmt.guardian'].sudo().search([('partner_id', '=', partner.id)])
        students |= guardians.student_link_ids.student_id
        return students.filtered(lambda s: s.state in ('active', 'suspended'))
