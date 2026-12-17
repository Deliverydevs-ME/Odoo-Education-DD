{
    'name': 'Education Management - Fees in Accounting',
    'version': '20.0.1.0.0',
    'summary': 'Shows the Education Fees menu inside the Accounting app (Odoo Enterprise)',
    'description': """
Auto-installed bridge. On Odoo Community the Education Fees menu lives in the Invoicing app;
when Enterprise Accounting (accountant) is installed this module moves it into the Accounting app.
""",
    'author': 'DeliveryDevs',
    'website': 'https://deliverydevs.com',
    'support': 'hello@deliverydevs.com',
    'category': 'Education/Education Management',
    'license': 'OPL-1',
    'images': ['static/description/banner.png'],
    'depends': ['edu_mgmt_fees', 'accountant'],
    'data': ['data/edu_mgmt_fees_menus.xml'],
    'assets': {
        'web.assets_tests': ['edu_mgmt_fees_accountant/static/tests/tours/*.js'],
    },
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
    'auto_install': True,
    'installable': True,
}
