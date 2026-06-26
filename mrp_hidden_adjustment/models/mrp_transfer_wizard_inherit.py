# -*- coding: utf-8 -*-
from odoo import models

class MrpTransferWizardInherit(models.TransientModel):
    _inherit = 'mrp.transfer.wizard'

    def _process_hidden_adjustment(self, data_list):
        """Dapur utama untuk memproses keranjang data menjadi Hidden Adjustment"""
        if not data_list:
            return {
                'type': 'ir.actions.client', 
                'tag': 'display_notification', 
                'params': {
                    'title': 'Data Kosong', 
                    'message': 'Tidak ada data komponen pada kategori ini untuk di-adjust.', 
                    'type': 'warning',
                    'sticky': False,
                }
            }

        mo = self.production_id
        
        # JALUR NINJA MULTI-ROUTING: Kelompokkan barang berdasarkan lokasi Meja tujuannya
        # Data dari SPB Wizard bawaan Autolote punya 'location_dest_id' (Target Meja)
        adjustments_to_create = {}
        
        for data in data_list:
            # Ambil lokasi meja spesifik, jika tidak ada fallback ke lokasi utama MO
            target_loc_id = data.get('location_dest_id') or mo.location_src_id.id
            
            if target_loc_id not in adjustments_to_create:
                adjustments_to_create[target_loc_id] = []
                
            adjustments_to_create[target_loc_id].append((0, 0, {
                'product_id': data['product_id'],
                'wip_current_qty': 0.0, 
                'suggested_add_qty': data['qty'], 
            }))

        # Buat dokumen Hidden Adjustment (Bisa lebih dari 1 jika rute mejanya beda-beda)
        created_adjs = self.env['mrp.hidden.adjustment']
        for loc_id, line_vals in adjustments_to_create.items():
            adj = self.env['mrp.hidden.adjustment'].create({
                'mrp_id': mo.id,
                'location_id': loc_id,  # LOKASI SPESIFIK MEJA PRODUKSI
                'state': 'scanned',
                'line_ids': line_vals
            })
            created_adjs |= adj

        # Jika hanya 1 dokumen yang tercipta, langsung buka form-nya
        if len(created_adjs) == 1:
            return {
                'name': 'Hidden WIP Adjustment',
                'type': 'ir.actions.act_window',
                'res_model': 'mrp.hidden.adjustment',
                'res_id': created_adjs.id,
                'view_mode': 'form',
                'target': 'main', 
            }
        # Jika tercipta banyak dokumen (karena multi-meja), buka list/tree view
        else:
            return {
                'name': 'Hidden WIP Adjustments (Multi-Location)',
                'type': 'ir.actions.act_window',
                'res_model': 'mrp.hidden.adjustment',
                'domain': [('id', 'in', created_adjs.ids)],
                'view_mode': 'tree,form',
                'target': 'main', 
            }

    def action_create_hidden_spb(self):
        moves_data = self.env.context.get('moves_to_transfer', [])
        return self._process_hidden_adjustment(moves_data)

    def action_create_hidden_pr(self):
        pr_data = self.env.context.get('pr_lines_data', [])
        return self._process_hidden_adjustment(pr_data)