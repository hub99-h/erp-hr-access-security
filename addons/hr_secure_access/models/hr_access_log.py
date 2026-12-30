from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.http import request


class HrAccessLog(models.Model):
    _name = 'hr.access.log'
    _description = 'HR Sensitive Data Access Log'
    _order = 'date desc, id desc'
    _rec_name = 'employee_name'

    date = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    user_id = fields.Many2one('res.users', string='User', required=True, readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', ondelete='set null', readonly=True)
    employee_name = fields.Char(string='Employee name', readonly=True)
    action = fields.Selection([('read', 'Viewed'), ('write', 'Changed')], required=True, readonly=True)
    source = fields.Selection([('employee', 'Employee record'), ('contract', 'Contract'), ('request', 'Approved request')], required=True, readonly=True)
    field_names = fields.Char(string='Fields', readonly=True)
    ip_address = fields.Char(string='IP address', readonly=True)

    @api.model
    def _log(self, employees, action, source, labels):
        ip = request.httprequest.remote_addr if request else False
        self.sudo().create([{
            'user_id': self.env.uid,
            'employee_id': emp.id,
            'employee_name': emp.name,
            'action': action,
            'source': source,
            'field_names': ', '.join(sorted(labels)),
            'ip_address': ip,
        } for emp in employees])

    def write(self, vals):
        raise UserError(_("Access log entries cannot be modified."))

    def unlink(self):
        if not self.env.su:
            raise UserError(_("Access log entries cannot be deleted."))
        return super().unlink()
