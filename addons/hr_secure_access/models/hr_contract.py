from odoo import fields, models

SENSITIVE_FIELDS = {'wage'}


class HrContract(models.Model):
    _inherit = 'hr.contract'

    # Field-level restriction: only contract administrators can read the wage
    wage = fields.Monetary(groups='hr_contract.group_hr_contract_manager')

    def _sensitive_labels(self, names):
        found = SENSITIVE_FIELDS & set(self._fields) & set(names)
        return [self._fields[name].string for name in found]

    def web_read(self, specification):
        result = super().web_read(specification)
        labels = self._sensitive_labels(specification)
        if labels and len(self) == 1 and self.employee_id:
            self.env['hr.access.log']._log(self.employee_id, 'read', 'contract', labels)
        return result

    def write(self, vals):
        labels = self._sensitive_labels(vals)
        result = super().write(vals)
        if labels:
            self.env['hr.access.log']._log(self.employee_id, 'write', 'contract', labels)
        return result
