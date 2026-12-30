from odoo import fields, models


class HrAccessDataView(models.TransientModel):
    _name = 'hr.access.data.view'
    _description = 'Read-only view of HR data opened by an approved request'

    request_id = fields.Many2one('hr.access.request', required=True, readonly=True)
    scope = fields.Selection(related='request_id.scope')
    employee_name = fields.Char(compute='_compute_data')
    private_phone = fields.Char(compute='_compute_data')
    private_email = fields.Char(compute='_compute_data')
    private_address = fields.Char(compute='_compute_data')
    bank_account = fields.Char(compute='_compute_data')
    identification_id = fields.Char(string='Identification No', compute='_compute_data')
    contract_name = fields.Char(string='Contract', compute='_compute_data')
    contract_dates = fields.Char(string='Dates', compute='_compute_data')
    wage = fields.Char(compute='_compute_data')

    def _compute_data(self):
        # Values are read at display time and never stored in the database
        for wizard in self:
            values = dict.fromkeys(['employee_name', 'private_phone', 'private_email', 'private_address',
                                    'bank_account', 'identification_id', 'contract_name',
                                    'contract_dates', 'wage'], False)
            request = wizard.request_id
            if request and request._is_open():
                employee = self.env['hr.employee'].sudo().browse(request.employee_id.id)
                values['employee_name'] = employee.name
                if request.scope == 'private':
                    address = [employee.private_street, employee.private_zip, employee.private_city]
                    values.update({
                        'private_phone': employee.private_phone,
                        'private_email': employee.private_email,
                        'private_address': ', '.join(part for part in address if part),
                        'bank_account': employee.bank_account_id.acc_number,
                        'identification_id': employee.identification_id,
                    })
                else:
                    contract = employee.contract_id
                    if contract:
                        values.update({
                            'contract_name': contract.name,
                            'contract_dates': '%s → %s' % (contract.date_start, contract.date_end or 'no end date'),
                            'wage': '%s %s' % (contract.wage, contract.currency_id.name or ''),
                        })
            wizard.update(values)
