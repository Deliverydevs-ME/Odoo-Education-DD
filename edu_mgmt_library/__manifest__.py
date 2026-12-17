{
    'name': 'Education Management - Library',
    'version': '19.0.1.0.0',
    'summary': 'Library catalogue, accession register, book issue / return / renewal, late fines and overdue list',
    'description': """
Education Management Library
=================
* Book catalogue: title, author, ISBN, publisher, edition, language (Urdu / English / Arabic ...), category
* Accession register: every physical copy with accession number, rack / shelf and condition
* Issue books to students and staff with loan period and borrowing limits
* Return, renewal, lost / damaged copies
* Automatic late fine per day (configurable)
* Overdue list and circulation analysis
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
        'data/edu_mgmt_library_data.xml',
        'views/edu_mgmt_library_views.xml',
    ],
    'installable': True,
    'application': False,
}
