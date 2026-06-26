# -*- coding: utf-8 -*-
{
    'name': "MRP Hidden WIP Adjustment",
    'summary': "Silently adjust WIP stock from Auto-Assign Wizard to resolve MO shortages.",
    'description': """
        Modul khusus untuk menambal kekurangan stok di lokasi Pre-Production (WIP).
        Dilengkapi dengan fitur Auto-Compute LIFO/FIFO dan "Jalur Ninja" untuk 
        menyembunyikan riwayat pergerakan stok dan jurnal akuntansi dari user standar.
    """,
    'author': "DPS-2025",
    'category': 'Manufacturing',
    'version': '16.0.1.0.0',
    # PENTING: Ganti 'mrp_auto_assign' dengan nama teknis modul pertamamu
    'depends': ['stock', 'mrp', 'account', 'mrp_auto_lot_reservation'], 
    'data': [
        'data/ir_sequence_data.xml',
        'security/hidden_adjustment_groups.xml',
        'security/ir.model.access.csv',
        'security/hidden_record_rules.xml',
        'views/mrp_hidden_adjustment_views.xml',
        'views/mrp_transfer_wizard_inherit_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}