from odoo import api, fields, models
from odoo.exceptions import UserError


class EduMgmtAdmissionAdmitWizard(models.TransientModel):
    _name = 'edu.mgmt.admission.admit.wizard'
    _description = 'Admit Applicants'

    application_ids = fields.Many2many(
        'edu.mgmt.admission.application', 'edu_mgmt_admit_wizard_application_rel', 'wizard_id', 'application_id',
        string='Applicants', required=True)
    class_id = fields.Many2one('edu.mgmt.class', compute='_compute_class', store=True)
    academic_year_id = fields.Many2one('edu.mgmt.academic.year', compute='_compute_class', store=True)
    section_id = fields.Many2one(
        'edu.mgmt.section', string='Section',
        domain="[('class_id', '=', class_id), ('academic_year_id', '=', academic_year_id)]",
        help='Leave empty to auto-distribute students into sections with free seats.')

    @api.depends('application_ids')
    def _compute_class(self):
        for wizard in self:
            registers = wizard.application_ids.register_id
            wizard.class_id = registers.class_id[:1] if len(registers.class_id) == 1 else False
            wizard.academic_year_id = (registers.academic_year_id[:1]
                                       if len(registers.academic_year_id) == 1 else False)

    def _auto_section(self, application):
        register = application.register_id
        domain = [('class_id', '=', register.class_id.id),
                  ('academic_year_id', '=', register.academic_year_id.id)]
        if register.campus_id:
            domain.append(('campus_id', '=', register.campus_id.id))
        if register.shift:
            domain.append(('shift', '=', register.shift))
        sections = self.env['edu.mgmt.section'].search(domain).filtered(lambda s: s.seats_available > 0)
        if application.gender in ('male', 'female'):
            wanted = 'boys' if application.gender == 'male' else 'girls'
            sections = (sections.filtered(lambda s: s.gender == wanted)
                        or sections.filtered(lambda s: s.gender == 'co'))
        if not sections:
            raise UserError(self.env._(
                'No section with free seats found for %(class)s (%(year)s). Create a section first.',
                **{'class': register.class_id.display_name, 'year': register.academic_year_id.name}))
        return sections.sorted(lambda s: (-s.seats_available, s.name))[0]

    def action_confirm(self):
        self.ensure_one()
        students = self.env['edu.mgmt.student']
        for application in self.application_ids:
            section = self.section_id or self._auto_section(application)
            students |= application._admit(section)
        action = {
            'type': 'ir.actions.act_window',
            'name': self.env._('Admitted Students'),
            'res_model': 'edu.mgmt.student',
            'view_mode': 'list,form',
            'domain': [('id', 'in', students.ids)],
        }
        if len(students) == 1:
            action.update(view_mode='form', res_id=students.id)
        return action
