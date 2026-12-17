{
    'name': 'Education Management - SMS & WhatsApp Notifications',
    'version': '18.0.1.0.0',
    'summary': 'SMS / WhatsApp gateways (any Pakistani SMS API, Twilio, WhatsApp Cloud API), message queue, '
               'bulk messages to parents and automatic alerts',
    'description': """
Education Management Notifications
=======================
* Gateways:
    - Generic HTTP API (works with most Pakistani SMS providers: Jazz, Telenor, Zong, Ufone resellers ...)
    - Twilio SMS and Twilio WhatsApp
    - Meta WhatsApp Cloud API
* Pakistani mobile number normalisation (0300-1234567, +92 300 1234567 -> 923001234567)
* Message queue with retry, delivery log and scheduled sending
* Bulk message composer for sections / classes / all students, to parents or students,
  with placeholders {student}, {father}, {class}, {roll_no}, {registration_no}
* With Attendance installed: absent alerts to parents
* With Fees installed: fee due reminders from the challan list
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_core'],
    'external_dependencies': {'python': ['requests']},
    'data': [
        'security/ir.model.access.csv',
        'data/edu_mgmt_notify_data.xml',
        'views/edu_mgmt_notify_views.xml',
    ],
    'installable': True,
    'application': False,
}
