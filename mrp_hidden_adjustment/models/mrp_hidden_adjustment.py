# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class MrpHiddenAdjustment(models.Model):
    _name = 'mrp.hidden.adjustment'
    _description = 'Hidden WIP Adjustment for MRP'
    _order = 'id desc'

    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, default=lambda self: _('New'))
    mrp_id = fields.Many2one('mrp.production', string='Manufacturing Order', required=True, states={'done': [('readonly', True)]})
    location_id = fields.Many2one('stock.location', string='WIP Location', required=True, domain="[('usage', '=', 'internal')]", states={'done': [('readonly', True)]})
    date = fields.Datetime(string='Date', default=fields.Datetime.now, readonly=True)
    user_id = fields.Many2one('res.users', string='Responsible', default=lambda self: self.env.user, readonly=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('scanned', 'Computed (From Wizard)'),
        ('done', 'Done & Auto-Reserved'),
        ('cancel', 'Cancelled')
    ], string='Status', default='draft', readonly=True)

    line_ids = fields.One2many('mrp.hidden.adjustment.line', 'adjustment_id', string='Shortage Details', states={'done': [('readonly', True)]})
    has_prior_adjustment = fields.Boolean(string="Has Prior Adjustment", compute='_compute_has_prior_adjustment')

    @api.depends('mrp_id', 'state')
    def _compute_has_prior_adjustment(self):
        for rec in self:
            if rec.mrp_id:
                domain = [('mrp_id', '=', rec.mrp_id.id), ('state', '=', 'done')]
                if isinstance(rec.id, int):
                    domain.append(('id', '!=', rec.id))
                prior = self.env['mrp.hidden.adjustment'].search(domain, limit=1)
                rec.has_prior_adjustment = bool(prior)
            else:
                rec.has_prior_adjustment = False

    @api.onchange('mrp_id')
    def _onchange_mrp_id(self):
        if self.mrp_id and self.mrp_id.location_src_id:
            self.location_id = self.mrp_id.location_src_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('mrp.hidden.adjustment') or _('New')
        return super().create(vals_list)

    # FIELD & FUNGSI LAMA TIDAK DIHAPUS AGAR DB TIDAK ERROR, TAPI DIPROTEKSI
    def action_compute_shortages(self):
        raise UserError(_("Fitur ini telah digantikan oleh Kalkulator Autolote. Silakan buat Adjustment melalui Wizard di dalam form MO."))

    def action_apply_hidden(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_("No adjustment lines to process."))

        before_time = fields.Datetime.now()
        Quant = self.env['stock.quant'].sudo()
        Lot = self.env['stock.lot'].sudo()
        all_inventory_adjustments = []

        for line in self.line_ids.filtered(lambda l: l.suggested_add_qty > 0):
            product = line.product_id
            location = self.location_id
            qty_to_add = line.suggested_add_qty
            tracking = product.tracking

            all_quants = Quant._gather(product, location)
            total_current_phys = sum(all_quants.mapped('quantity'))
            quants = all_quants.filtered(lambda q: q.quantity > 0).sorted('in_date')

            if tracking == 'none':
                all_inventory_adjustments.append({
                    'product_id': product.id,
                    'location_id': location.id,
                    'lot_id': False,
                    'inventory_quantity': total_current_phys + qty_to_add,
                })

            elif tracking == 'serial':
                for _ in range(int(qty_to_add)):
                    new_sn_name = self.env['ir.sequence'].next_by_code('mrp.hidden.sn') or f"SN-WIP-{self.id}-{_}"
                    new_lot = Lot.create({'name': new_sn_name, 'product_id': product.id, 'company_id': self.env.company.id})
                    all_inventory_adjustments.append({
                        'product_id': product.id,
                        'location_id': location.id,
                        'lot_id': new_lot.id,
                        'inventory_quantity': 1,
                    })

            elif tracking == 'lot':
                # JALUR NINJA: Numpang ke Lot Terakhir
                newest_quant = quants[-1:] if quants else False
                if newest_quant:
                    lot_to_use = newest_quant.lot_id
                    qty_after = newest_quant.quantity + qty_to_add
                else:
                    lot_name = f"LOT-ADJ-{self.mrp_id.name}"
                    lot_to_use = Lot.create({'name': lot_name, 'product_id': product.id, 'company_id': self.env.company.id})
                    qty_after = qty_to_add

                all_inventory_adjustments.append({
                    'product_id': product.id,
                    'location_id': location.id,
                    'lot_id': lot_to_use.id,
                    'inventory_quantity': qty_after,
                })

        if all_inventory_adjustments:
            quants = Quant.with_context(inventory_mode=True).create(all_inventory_adjustments)
            quants.action_apply_inventory()

            # Tandai jurnal & riwayat stock move agar bisa disembunyikan dari user biasa
            product_ids = self.line_ids.mapped('product_id').ids
            moves_to_update = self.env['stock.move'].sudo().search([
                ('product_id', 'in', product_ids),
                ('state', '=', 'done'),
                ('create_date', '>=', before_time),
                ('is_inventory', '=', True)
            ])

            if moves_to_update:
                moves_to_update.write({'reference': f"WIP Quick Adjust: {self.mrp_id.name}", 'x_is_hidden_adjustment': True})
                moves_to_update.mapped('move_line_ids').write({'x_is_hidden_adjustment': True})

                svls = self.env['stock.valuation.layer'].sudo().search([('stock_move_id', 'in', moves_to_update.ids)])
                if svls:
                    svls.write({'x_is_hidden_adjustment': True, 'description': f"WIP Quick Adjust: {self.mrp_id.name}"})
                    account_moves = svls.mapped('account_move_id')
                    if account_moves:
                        account_moves.write({'x_is_hidden_adjustment': True, 'ref': f"WIP Quick Adjust: {self.mrp_id.name}"})

        # =========================================================================
        # EKSEKUSI PAMUNGKAS: LANGSUNG AUTO-RESERVE BARANG YANG BARU DISUNTIKKAN!
        # =========================================================================
        if hasattr(self.mrp_id, '_precision_action_assign'):
            self.mrp_id._precision_action_assign()
        else:
            self.mrp_id.action_assign()

        self.write({'state': 'done'})
        return True


class MrpHiddenAdjustmentLine(models.Model):
    _name = 'mrp.hidden.adjustment.line'
    _description = 'Hidden WIP Adjustment Line'

    adjustment_id = fields.Many2one('mrp.hidden.adjustment', 'Adjustment', ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Product', required=True)
    product_uom_id = fields.Many2one('uom.uom', 'UoM', related='product_id.uom_id')

    # FIELD LAMA TIDAK DIHAPUS (HANYA DISEMBUNYIKAN DI VIEW)
    mo_needed_qty = fields.Float('MO Required', readonly=True)
    wip_current_qty = fields.Float('Current WIP Qty', readonly=True)
    suggested_add_qty = fields.Float('Qty to Add (Hidden)')
    new_total_qty = fields.Float('Target WIP Qty', compute='_compute_new_total', store=True, readonly=True)

    @api.depends('wip_current_qty', 'suggested_add_qty')
    def _compute_new_total(self):
        for line in self:
            line.new_total_qty = line.wip_current_qty + line.suggested_add_qty
