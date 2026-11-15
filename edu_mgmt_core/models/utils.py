import re

from odoo.exceptions import ValidationError

CNIC_DIGITS = re.compile(r'^\d{13}$')


def normalize_cnic(value):
    """Return a NADRA formatted CNIC / B-Form (12345-1234567-1) or the value unchanged."""
    if not value:
        return value
    digits = re.sub(r'\D', '', value)
    if CNIC_DIGITS.match(digits):
        return f'{digits[:5]}-{digits[5:12]}-{digits[12]}'
    return value.strip()


def check_cnic(env, value, label):
    if not value or not env.company.edu_mgmt_validate_cnic:
        return
    if not CNIC_DIGITS.match(re.sub(r'\D', '', value)):
        raise ValidationError(env._(
            '%(label)s "%(value)s" is not valid. It must contain 13 digits (12345-1234567-1).',
            label=label, value=value))
