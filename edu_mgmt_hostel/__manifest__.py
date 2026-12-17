{
    'name': 'Education Management - Hostel',
    'version': '19.0.1.0.0',
    'summary': 'Boys & girls hostels, rooms and beds, student allocation, room rent and mess charges',
    'description': """
Education Management Hostel
================
* Hostels (boys / girls / staff) with warden and contact
* Rooms with floor, type (single / double / dormitory), beds and monthly rent
* Mess (dining) charges per hostel
* Student allocation with bed number, gender check, capacity control and one active allocation per student
* Vacate, room transfer, occupancy overview
* With Education Management Fees installed, hostel rent and mess charges are added to fee challans automatically
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_core'],
    'data': [
        'security/ir.model.access.csv',
        'views/edu_mgmt_hostel_views.xml',
    ],
    'installable': True,
    'application': False,
}
