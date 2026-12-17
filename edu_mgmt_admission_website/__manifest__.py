{
    'name': 'Education Management - Online Admissions (Website)',
    'version': '18.0.1.0.0',
    'summary': 'Online admission form on the website, application tracking and entry test admit card download',
    'description': """
Education Management Online Admissions
===========================
* "Admissions" page listing all open admission campaigns with seats, last date and fee
* Online application form: applicant & guardian details, B-Form / CNIC, domicile, quota,
  SSC / HSSC marks, photo and document uploads
* Duplicate application protection (same B-Form / CNIC per campaign)
* Confirmation page with application number
* Application status page (application no. + CNIC): status, merit position, test roll number,
  entry test admit card PDF download
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_admission', 'website'],
    'data': [
        'data/edu_mgmt_admission_website_data.xml',
        'views/edu_mgmt_admission_website_templates.xml',
        'views/edu_mgmt_admission_register_views.xml',
    ],
    'installable': True,
    'application': False,
}
