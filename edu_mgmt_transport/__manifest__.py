{
    'name': 'Education Management - Transport',
    'version': '18.0.1.0.0',
    'summary': 'School vans & buses, routes with stops and pickup times, student allocation, capacity, driver details',
    'description': """
Education Management Transport
===================
* Vehicles: registration no., type (van / coaster / bus), capacity, driver & conductor with CNIC / licence,
  fitness / route permit expiry
* Routes with ordered stops, pickup and drop times and monthly fee (per route or per stop)
* Student allocation with pick-up only / drop only / both, capacity control and one active allocation per student
* Route sheet (student list with stops and guardian phones) for drivers
* With Education Management Fees installed, transport fee is added to fee challans automatically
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
        'views/edu_mgmt_transport_views.xml',
    ],
    'installable': True,
    'application': False,
}
