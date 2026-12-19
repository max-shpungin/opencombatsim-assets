"""Colocated shafts and slides. The child is the only physical fitting.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import bpy
from ocs_mil_std.controls import stamp_ocs_control_extras


def bearing(child, name):
    """Insert a concentrically mounted pivot without changing any rest pose."""
    node = bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(node)
    node.parent = child.parent
    node.matrix_basis = child.matrix_basis.copy()
    child.parent = node
    child.matrix_basis.identity()
    child.location = (0,0,0)
    child.rotation_euler = (0,0,0)
    child.scale = (1,1,1)
    return node


def cage(child):
    seat = child['ocs_seat_id']
    key = ('rear_' if seat else '')+'stby_adi_pull_btn'
    pivot = bearing(child,key)
    stamp_ocs_control_extras(pivot,key,'momentary',seat,'y',0,'0.0,1.0','pushbutton_momentary')
    pivot['ocs_travel_mm'] = -2.4
    pivot['ocs_coaxial'] = child['ocs_control_id']
    pivot['ocs_legend'] = 'PULL TO CAGE'
    child['ocs_coaxial'] = key


def alias(child, key, seat, label):
    """Retain a second binding on one shaft. Consumers write one value only.

    The child contains the hardware, the parent carries the compatibility ID.
    Applying either ID rotates the same part. Never apply a value at both nodes.
    """
    node = bearing(child,key)
    for attr in ('ocs_control_kind','ocs_range_deg','ocs_axis','ocs_sound_profile',
                 'ocs_detents','ocs_travel_mm','ocs_travel_m'):
        if attr in child:
            node[attr] = child[attr]
    node['ocs_seat_id'] = seat
    node['ocs_control_id'] = key
    node['ocs_alias_of'] = child['ocs_control_id']
    node['ocs_legend'] = label
    child['ocs_alias_id'] = key
    return node
