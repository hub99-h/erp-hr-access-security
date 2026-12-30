from odoo import models

SENSITIVE_FIELDS = {
    'private_street', 'private_street2', 'private_city', 'private_zip',
    'private_state_id', 'private_country_id', 'private_phone', 'private_email',
    'bank_account_id', 'identification_id', 'ssnid', 'passport_id',
    'birthday', 'place_of_birth', 'country_of_birth', 'permit_no', 'visa_no',
    'emergency_contact', 'emergency_phone', 'marital', 'children',
}


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def _sensitive_labels(self, names):
        found = SENSITIVE_FIELDS & set(self._fields) & set(names)
        return [self._fields[name].string for name in found]

    def web_read(self, specification):
        result = super().web_read(specification)
        labels = self._sensitive_labels(specification)
        if labels and len(self) == 1:
            self.env['hr.access.log']._log(self, 'read', 'employee', labels)
        return result

    def write(self, vals):
        labels = self._sensitive_labels(vals)
        result = super().write(vals)
        if labels:
            self.env['hr.access.log']._log(self, 'write', 'employee', labels)
        return result
