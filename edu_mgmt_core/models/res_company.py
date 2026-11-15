from odoo import fields, models

INSTITUTION_TYPES = [
    ('school', 'School'),
    ('college', 'College'),
    ('university', 'University'),
    ('academy', 'Academy / Coaching Centre'),
    ('madrasa', 'Madrasa / Islamic Institute'),
    ('institute', 'Technical / Vocational Institute'),
]


class ResCompany(models.Model):
    _inherit = 'res.company'

    edu_mgmt_institution_type = fields.Selection(
        INSTITUTION_TYPES, string='Institution Type', default='school')
    edu_mgmt_validate_cnic = fields.Boolean(
        string='Validate CNIC / B-Form', default=True,
        help='Enforce the Pakistani NADRA format 12345-1234567-1 on CNIC and B-Form numbers.')
    edu_mgmt_registration_no = fields.Char(
        string='Registration / Affiliation No.',
        help='PEIRA / PSRA / BISE / HEC registration or affiliation number printed on certificates.')
