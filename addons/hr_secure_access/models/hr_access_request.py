from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

PROTECTED_FIELDS = {'state', 'approver_id', 'decided_by', 'decided_on', 'requester_id'}

PRIVATE_LABELS = ['Private Phone', 'Private Email', 'Private Address', 'Bank Account Number', 'Identification No']
CONTRACT_LABELS = ['Contract', 'Wage']


class HrAccessRequest(models.Model):
    _name = 'hr.access.request'
    _description = 'Temporary access request to HR data'
    _order = 'id desc'

    name = fields.Char(string='Reference', default='New', readonly=True, copy=False)
    requester_id = fields.Many2one('res.users', string='Requested by', required=True, readonly=True,
                                   default=lambda self: self.env.user)
    employee_id = fields.Many2one('hr.employee.public', string='Employee', required=True)
    scope = fields.Selection([('private', 'Private information'), ('contract', 'Contract and wage')],
                             string='Data requested', required=True, default='private')
    reason = fields.Text(string='Justification', required=True)
    date_end = fields.Datetime(string='Access until', required=True,
                               default=lambda self: fields.Datetime.now() + timedelta(days=1))
    approver_id = fields.Many2one('res.users', string='Approver', readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved'),
                              ('rejected', 'Rejected'), ('expired', 'Expired')],
                             default='draft', required=True, readonly=True)
    decided_by = fields.Many2one('res.users', string='Decided by', readonly=True)
    decided_on = fields.Datetime(string='Decided on', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self.env.context.get('hr_access_workflow'):
                for key in PROTECTED_FIELDS:
                    vals.pop(key, None)
                vals['requester_id'] = self.env.uid
            vals['name'] = self.env['ir.sequence'].sudo().next_by_code('hr.access.request') or 'New'
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.context.get('hr_access_workflow'):
            if PROTECTED_FIELDS & set(vals):
                raise UserError(_("The state of a request only changes through its buttons."))
            if any(request.state != 'draft' for request in self):
                raise UserError(_("Only a draft request can be changed."))
        return super().write(vals)

    def _workflow_write(self, vals):
        return self.with_context(hr_access_workflow=True).sudo().write(vals)

    def _find_approver(self):
        """The requester's own manager; empty means an HR manager decides."""
        employee = self.env['hr.employee'].sudo().search([('user_id', '=', self.requester_id.id)], limit=1)
        return employee.parent_id.user_id

    def action_submit(self):
        for request in self:
            if request.requester_id != self.env.user:
                raise AccessError(_("Only the requester can submit this request."))
            if request.state != 'draft':
                raise UserError(_("Only a draft request can be submitted."))
            if request.date_end <= fields.Datetime.now():
                raise UserError(_("The end of the access must be in the future."))
            request._workflow_write({'state': 'submitted', 'approver_id': request._find_approver().id})

    def _check_can_decide(self):
        user = self.env.user
        for request in self:
            if request.state != 'submitted':
                raise UserError(_("Only a submitted request can be approved or rejected."))
            if request.requester_id == user:
                raise AccessError(_("Nobody can approve or reject their own request."))
            if user != request.approver_id and not user.has_group('hr.group_hr_manager'):
                raise AccessError(_("Only the requester's manager or an HR manager can decide."))

    def action_approve(self):
        self._check_can_decide()
        self._workflow_write({'state': 'approved', 'decided_by': self.env.uid,
                              'decided_on': fields.Datetime.now()})

    def action_reject(self):
        self._check_can_decide()
        self._workflow_write({'state': 'rejected', 'decided_by': self.env.uid,
                              'decided_on': fields.Datetime.now()})

    def _is_open(self):
        self.ensure_one()
        return (self.state == 'approved' and self.requester_id == self.env.user
                and fields.Datetime.now() <= self.date_end)

    def action_view_data(self):
        self.ensure_one()
        if self.requester_id != self.env.user:
            raise AccessError(_("Only the requester can use this access."))
        if self.state != 'approved':
            raise UserError(_("This request is not approved."))
        if fields.Datetime.now() > self.date_end:
            raise UserError(_("This access has expired."))
        employee = self.env['hr.employee'].sudo().browse(self.employee_id.id)
        labels = PRIVATE_LABELS if self.scope == 'private' else CONTRACT_LABELS
        self.env['hr.access.log']._log(employee, 'read', 'request', labels)
        wizard = self.env['hr.access.data.view'].create({'request_id': self.id})
        return {
            'type': 'ir.actions.act_window',
            'name': _("Data of %s (%s)", employee.name, self.name),
            'res_model': 'hr.access.data.view',
            'res_id': wizard.id,
            'view_mode': 'form',
            'target': 'new',
        }

    @api.model
    def _cron_expire_requests(self):
        expired = self.sudo().search([('state', '=', 'approved'), ('date_end', '<', fields.Datetime.now())])
        expired._workflow_write({'state': 'expired'})
