"""Transient material graphs for the content-only 5.9 P-11 review.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import re

import unreal as ue

editor=ue.MaterialEditingLibrary
PROP=ue.MaterialProperty
KIND=ue.CustomMaterialOutputType
SAMPLER=ue.MaterialSamplerType


def slots(doc,components):
    """Retain the original import. Check each binding before supplying a MID."""
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        component=components[node['name']]
        primitives=doc['meshes'][node['mesh']]['primitives']
        assert component.get_num_materials()==len(primitives)
        for i,primitive in enumerate(primitives):
            material=doc['materials'][primitive['material']]
            name=component.get_material(i).get_name()
            assert re.sub('[^a-zA-Z0-9-]','_',material['name'])==name,(node['name'],i,material['name'],name)
            yield node,component,i,material


def vector(mid,key,values):
    mid.set_vector_parameter_value(key,ue.LinearColor(*values,1.))


class Graph:
    """The harness keeps graphs, instances and render targets in memory."""
    def __init__(self,unlit=False,two_sided=True,blend=None):
        self.material=ue.Material()
        m=self.material
        if blend is not None:
            m.set_editor_property('blend_mode',blend)
        m.set_editor_property('two_sided',two_sided)
        m.set_editor_property('shading_model',ue.MaterialShadingModel.MSM_UNLIT
                              if unlit else ue.MaterialShadingModel.MSM_DEFAULT_LIT)
        self.inputs={}
        self.items=[]

    def node(self,kind,**fields):
        obj=editor.create_material_expression(self.material,getattr(ue,'MaterialExpression'+kind))
        assert obj,kind
        for key,value in fields.items():
            obj.set_editor_property(key,value)
        self.items.append(obj)
        return obj

    def param(self,name,value=None):
        if isinstance(value,(float,int)):
            src=self.node('ScalarParameter',parameter_name=name,default_value=float(value))
        else:
            src=self.node('VectorParameter',parameter_name=name,default_value=ue.LinearColor(*(value or (0.,0.,0.)),1.))
        self.inputs[name]=src
        return src

    def tex(self,name,texture,sampler=SAMPLER.SAMPLERTYPE_LINEAR_COLOR,object_only=True):
        src=self.node('TextureObjectParameter' if object_only else 'TextureSampleParameter2D',
                      parameter_name=name,texture=texture,sampler_type=sampler)
        self.inputs[name]=src
        return src

    def custom(self,code,pins,size=3):
        def pin(name):
            item=ue.CustomInput()
            item.set_editor_property('input_name',name)
            return item
        if isinstance(pins,str):
            pins=pins.split()
        src=self.node('Custom',inputs=[pin(key) for key in pins],
                      code=code,output_type=getattr(KIND,'CMOT_FLOAT'+str(size)))
        for key in pins:
            self.connect(self.inputs[key],src,key)
        return src

    @staticmethod
    def connect(src,dst,key,field=''):
        if not editor.connect_material_expressions(src,field,dst,key):
            raise ValueError(('Material pin',key,src,dst,field))

    @staticmethod
    def assign(src,key,field=''):
        if not editor.connect_material_property(src,field,getattr(PROP,'MP_'+key)):
            raise ValueError(('Material output',key))

    def compile(self):
        editor.recompile_material(self.material)
        return self.material
