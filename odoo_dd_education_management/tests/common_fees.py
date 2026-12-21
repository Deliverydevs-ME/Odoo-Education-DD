def ensure_accounting(env):
    """Make fee tests independent of how the database was set up.

    On a fresh database without a configured chart of accounts there is no sales journal:
    load Odoo's generic chart for the test company (rolled back with the test transaction).
    """
    company = env.company
    if not env['account.journal'].search_count([('type', '=', 'sale'), ('company_id', '=', company.id)]):
        env['account.chart.template'].try_loading('generic_coa', company=company, install_demo=False)
