# -*- coding: utf-8 -*-
from odoo import fields, models

class StockMove(models.Model):
    _inherit = 'stock.move'
    x_is_hidden_adjustment = fields.Boolean(string="Hidden Adjustment", default=False, index=True, copy=False)

class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'
    x_is_hidden_adjustment = fields.Boolean(string="Hidden Adjustment", default=False, index=True, copy=False)

class StockValuationLayer(models.Model):
    _inherit = 'stock.valuation.layer'
    x_is_hidden_adjustment = fields.Boolean(string="Hidden Adjustment", default=False, index=True, copy=False)

class AccountMove(models.Model):
    _inherit = 'account.move'
    x_is_hidden_adjustment = fields.Boolean(string="Hidden Adjustment", default=False, index=True, copy=False)
