import bpy
import math
import sys
import time
from importlib import import_module
from mathutils import Euler, Vector

WARN_CUTS = 500
_ACTIVE_JOB = None
SOURCE = 'swpb_original'
SUPPORTED = ('Round', 'Ellipse', 'Slot', 'Square', 'Hexagon', 'Triangle')
SIZES = {'Square': 4, 'Hexagon': 6, 'Triangle': 3}
XYZ = (0., 0., 1.)

def runtime():
    for key, mod in tuple(sys.modules.items()):
        if mod and (key == 'nurbs_modeling' or key.endswith('.nurbs_modeling')) and hasattr(mod, 'store'):
            st = import_module(key+'.store')
            kernel = import_module(key+'.kernel').load()
            if kernel: return st, kernel
    raise ValueError("Enable NURBS Proto 0.16.0 first.")

def find_modifier(o):
    return next((m for m in o.modifiers if m.type == 'NODES' and m.node_group and
                 m.node_group.name.startswith('Swbaek Perforate 1.0.5')), None) if o else None

def sock(m, name):
    return getattr(m.properties.inputs, next(s.identifier for s in m.node_group.interface.items_tree
                   if s.item_type=='SOCKET' and s.in_out=='INPUT' and s.name==name))

def linked(node, name):
    return node.inputs[name].links[0].from_socket

def set_attribute(ng, g, name, kind, value):
    n=ng.nodes.new('GeometryNodeStoreNamedAttribute')
    n.data_type=kind
    n.domain='POINT'
    n.inputs['Name'].default_value=name
    ng.links.new(g,n.inputs['Geometry'])
    if isinstance(value,bpy.types.NodeSocket): ng.links.new(value,n.inputs['Value'])
    else: n.inputs['Value'].default_value=value
    return n.outputs['Geometry']

def read_pattern(context, o, mod, shape):
    # Read the graph's own effective instance transforms and original profile, without
    # evaluating its mesh Boolean or reconstructing grids/normals/masks independently.
    values={}
    for s in mod.node_group.interface.items_tree:
        if s.item_type!='SOCKET' or s.in_out!='INPUT': continue
        p=getattr(mod.properties.inputs,s.identifier,None)
        if p is not None and hasattr(p,'value'):
            v=p.value
            if v is not None and not isinstance(v,(str,float,int,bool,bpy.types.ID)): v=tuple(v)
            values[s.identifier]=(v,p.type,getattr(p,'attribute_name',None))
    ng=mod.node_group.copy()
    tmp=None
    evaluated=None
    mesh=None
    try:
        inst=ng.nodes.get('Instance on Points')
        if not inst or inst.label!='One cutter per valid hit': raise ValueError('This edited node graph is not supported.')
        rot=ng.nodes.new('FunctionNodeRotationToEuler')
        ng.links.new(linked(inst,'Rotation'),rot.inputs[0])
        g=linked(inst,'Points')
        g=set_attribute(ng,g,'_swpb_rotation','FLOAT_VECTOR',rot.outputs[0])
        g=set_attribute(ng,g,'_swpb_scale','FLOAT_VECTOR',linked(inst,'Scale'))
        g=set_attribute(ng,g,'_swpb_depth','FLOAT',ng.nodes['Math.100'].outputs[0])
        if shape in SIZES or shape in ('Slot','Ellipse'):
            profile=set_attribute(ng,linked(inst,'Instance'),'_swpb_profile','BOOLEAN',True)
            join=ng.nodes.new('GeometryNodeJoinGeometry')
            ng.links.new(profile,join.inputs[0])
            ng.links.new(g,join.inputs[0])
            g=join.outputs[0]
        out=next(n for n in ng.nodes if n.type=='GROUP_OUTPUT' and n.is_active_output)
        ng.links.new(g,out.inputs[0])
        # Copy object slot overrides and vertex-group definitions; use the unmodified CAD display mesh.
        tmp=o.copy()
        for m in list(tmp.modifiers):
            tmp.modifiers.remove(m)
        tmp.animation_data_clear()
        for c in list(tmp.constraints):tmp.constraints.remove(c)
        tmp.parent=None
        tmp.matrix_world=o.matrix_world.copy()
        tmp.hide_viewport=False
        tmp.hide_render=True
        context.scene.collection.objects.link(tmp)
        gn=tmp.modifiers.new('Read Perforate instance transforms','NODES')
        gn.node_group=ng
        for key,(v,mode,attr) in values.items():
            p=getattr(gn.properties.inputs,key)
            p.value=v
            if attr is not None:
                p.attribute_name=attr
                p.type=mode
        dg=context.evaluated_depsgraph_get()
        evaluated=tmp.evaluated_get(dg)
        mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=dg)
        marker=mesh.attributes.get('_swpb_profile')
        profile,poses=[],[]
        scale=mesh.attributes.get('_swpb_scale')
        rot=mesh.attributes.get('_swpb_rotation')
        depth=mesh.attributes.get('_swpb_depth')
        if not (scale and rot and depth):raise ValueError('No valid pattern points on this surface.')
        for i,v in enumerate(mesh.vertices):
            if marker and marker.data[i].value:
                profile.append(tuple(v.co))
                continue
            sx,sy,sz=scale.data[i].vector
            depth_i=depth.data[i].value*sz
            if depth_i<=1e-7 or min(sx,sy)<=1e-7: raise ValueError('A cutter has zero width or depth.')
            rot_i=Euler(tuple(rot.data[i].vector)).to_quaternion()
            poses.append((v.co.copy(),rot_i,sx,sy,depth_i))
        if not poses:raise ValueError('No valid pattern points: check the offset, area, mask and minimum diameter.')
        return poses,profile
    finally:
        if evaluated is not None and mesh is not None:evaluated.to_mesh_clear()
        if tmp is not None:bpy.data.objects.remove(tmp,do_unlink=True)
        bpy.data.node_groups.remove(ng)

def profile_geometry(k,shape,raw,aspect,sx,sy,h):
    if shape in ('Round','Ellipse'):
        b=k.create_cylinder((0.,0.,0.),sx,h)
        y=sy/sx*(aspect if shape=='Ellipse' else 1.)
        if abs(y-1.)>1e-6: b=k.scale(b,(1.,y,1.))
        return b
    if shape=='Slot':
        r=aspect
        a=1.-r
        if a<1e-7: return profile_geometry(k,'Round',[],1.,sx,sy,h)
        start=lambda x,y:(x*sx,y*sx,0.)
        r0=r*sx
        cx=a*sx
        edges=[k.create_arc((cx,0.,0.),r0,-90.,90.),
               k.create_line_segment(start(a,r),start(-a,r)),
               k.create_arc((-cx,0.,0.),r0,90.,270.),
               k.create_line_segment(start(-a,-r),start(a,-r))]
        b=k.linear_sweep(edges,XYZ,h)
        if abs(sy/sx-1.)>1e-6: b=k.scale(b,(1.,sy/sx,1.))
        return b
    z=min(z for x,y,z in raw)
    ring=sorted([(x*sx,y*sy,0.) for x,y,zz in raw if abs(zz-z)<1e-7],key=lambda p:math.atan2(p[1],p[0]))
    if len(ring)!=SIZES[shape]:raise ValueError('The polygon profile has been edited and cannot be converted exactly.')
    return k.linear_sweep([k.create_line_segment(p,ring[(i+1)%len(ring)]) for i,p in enumerate(ring)],XYZ,h)

def select(context,o):
    for x in context.selected_objects:x.select_set(False)
    o.hide_set(False)
    o.select_set(True)
    context.view_layer.objects.active=o

def prepare(context,o):
    mod=find_modifier(o)
    if not mod: raise ValueError('Add Swbaek Perforate 1.0.5 to the original body first.')
    if any(m!=mod and m.show_viewport for m in o.modifiers):
        raise ValueError('Disable other viewport modifiers first; the bridge reads only Perforate.')
    if not o.get('nproto_brep'): raise ValueError('Select a NURBS Proto CAD body, not a mesh-only object.')
    shape=sock(mod,'Shape').value
    if shape not in SUPPORTED: raise ValueError('Custom cutters are not supported. Choose a built-in Perforate profile.')
    op=sock(mod,'Operation').value
    st,k=runtime()
    b=st.get_brep(o).copy()
    if not b.is_manifold_solid(): raise ValueError('The source is an open CAD surface. Add thickness or close the shell in NURBS Proto first.')
    t=time.perf_counter()
    poses,raw=read_pattern(context,o,mod,shape)
    return dict(source=o, matrix=o.matrix_world.copy(), rev=o.get(st.PROP_REV), scene=context.scene,
                store=st, kernel=k, body=b, shape=shape, operation=op, poses=poses, raw=raw,
                extraction=time.perf_counter()-t,
                aspect=min(1.,max(.12,float(sock(mod,'Aspect Ratio').value))))

def cut_steps(job):
    b=job['body'];k=job['kernel'];shape=job['shape'];raw=job['raw'];aspect=job['aspect']
    raised=job['operation']=='Emboss'
    before=abs(b.volume(1e-7))
    templates={}
    operation=k.BooleanOp.UNION if raised else k.BooleanOp.DIFFERENCE
    for i,(center,q,sx,sy,h) in enumerate(job['poses'],1):
        key=tuple(round(v,10) for v in (sx,sy,h))
        if key not in templates:
            tool=profile_geometry(k,shape,raw,aspect,sx,sy,h)
            if not tool.is_manifold_solid(): raise ValueError(f'{shape} could not form a closed tool.')
            templates[key]=tool
        tool=templates[key].copy()
        k.translate(tool,(0.,0.,-h/2))
        axis,angle=q.to_axis_angle()
        if abs(angle)>1e-7:k.rotate(tool,(0.,0.,0.),tuple(axis),math.degrees(angle))
        k.translate(tool,tuple(center))
        out=k.boolean(b,tool,operation=operation)
        if not out or not out.face_count():raise ValueError(f'Boolean failed at cutter {i}; no result was replaced.')
        b=out
        yield i
    after=abs(b.volume(1e-7))
    if not b.is_manifold_solid() or (after-before)*(1 if raised else -1)<=1e-13:
        raise ValueError('No valid solid change. Check cutter depth, embed, and pattern coverage.')
    job['result']=b

def create_display(context,st,name,b,matrix,fast=True):
    original=st.write_mesh
    draft=st.DRAFT[0]
    st.DRAFT[0]=True
    def display_only(obj,brep,ctx=None):
        if brep is not b:
            return original(obj,brep,ctx)
        # Native triangulation for display only. No BRep faces, trims, tolerance, or STEP data changes.
        import numpy as np
        try:
            bb=brep.bounding_box()
            diag=(Vector(bb[1])-Vector(bb[0])).length
            chord,angle=st.tess_settings(ctx)
            pb,failed=brep.tessellate(chord_height_tolerance=max(chord*diag,1e-7),
                curve_angle_tolerance_deg=max(12.,min(18.,angle*2.)),
                surface_angle_tolerance_deg=max(12.,min(22.,angle*2.)),
                max_edge_length=0.0,allow_partial=True,return_failures=True)
            a=pb.to_numpy_arrays()
            f=np.asarray(a['faces'])
            if failed or len(f)==0 or len(f)%4 or not np.all(f[0::4]==3):
                return original(obj,brep,ctx)
            tri_all=f.reshape(-1,4)[:,1:]
            keep=(tri_all[:,0]!=tri_all[:,1])&(tri_all[:,1]!=tri_all[:,2])&(tri_all[:,2]!=tri_all[:,0])
            tri=tri_all[keep]
            if not len(tri): return original(obj,brep,ctx)
            st._write_quick_mesh(obj,a['points'],a['normals'],tri)
            # Shared vertex normals are fine on smooth walls, but can bend the flat
            # floor at the cut rim. Use the kernel's facet normal only at steep corners.
            face_n=np.asarray(a.get('face_normals'))
            if face_n.shape==(len(tri_all),3) and len(obj.data.loops)==3*len(tri):
                face_n=face_n[keep,None,:]
                v_n=np.asarray(a['normals'])[tri]
                dot=np.sum(v_n*face_n,axis=-1)
                split=np.where((dot<.89)[...,None],face_n,v_n)
                if np.isfinite(split).all():
                    obj.data.normals_split_custom_set(split.reshape(-1,3).tolist())
                    obj.data.update()
            obj['swpb_fast_display']=True
        except Exception as exc:
            print('Perforate Bridge display fallback:',exc,flush=True)
            original(obj,brep,ctx)
    try:
        if fast: st.write_mesh=display_only
        return st.new_object(context,name,b,matrix)
    finally:
        st.write_mesh=original
        st.DRAFT[0]=draft

def finish(context,job):
    o=job['source'];st=job['store'];b=job['result']
    if context.scene!=job['scene'] or o.name not in context.view_layer.objects or o.get(st.PROP_REV)!=job['rev']:
        raise ValueError('The source CAD body or view layer changed. Run the conversion again.')
    existing=[x for x in context.scene.objects if x.get(SOURCE)==o]
    t=time.perf_counter()
    result=create_display(context,st,o.name+' - Perforate CAD',b,job['matrix'])
    result[SOURCE]=o
    result['swpb_source_was_render_hidden']=o.hide_render
    result.hide_render=o.hide_render
    result['swpb_operation']=job['operation']
    result['swpb_count']=len(job['poses'])
    result['swpb_read_seconds']=job['extraction']
    result['swpb_cut_seconds']=job.get('cut_seconds',0.)
    result['swpb_display_seconds']=time.perf_counter()-t
    select(context,result)
    o.hide_set(True)
    o.hide_render=True
    for x in existing:
        x.hide_set(True)
        if len(x.users_scene)==1 and x.library is None:
            me=x.data
            bpy.data.objects.remove(x,do_unlink=True)
            if me and not me.users:bpy.data.meshes.remove(me)
    result.name=o.name+' - Perforate CAD'
    return result

class SWPB_OT_convert(bpy.types.Operator):
    bl_idname='swp_bridge.convert'
    bl_label='Convert to NURBS'
    bl_description='Bake the current Perforate modifier as a separate CAD solid, or return to the source to revise and rebake'
    bl_options={'UNDO'}
    reviewed: bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})

    def draw(self,context):
        n=len(self.job['poses'])
        col=self.layout.column(align=True)
        col.label(text=f'{n:,} cutters detected (advisory at {WARN_CUTS}).',icon='ERROR')
        col.label(text='Large patterns can take time. No cutters will be skipped.')
        col.label(text='Press Esc during cutting to keep the original unchanged.')

    def invoke(self,context,event):
        if _ACTIVE_JOB:
            self.report({'WARNING'},'A Perforate conversion is already running.')
            return {'CANCELLED'}
        o=context.object
        if not o or o.mode!='OBJECT': return {'CANCELLED'}
        if o.get(SOURCE): return self.execute(context)
        try:
            self.job=prepare(context,o)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        if len(self.job['poses'])>WARN_CUTS:
            return context.window_manager.invoke_props_dialog(self,width=434,title='Large Perforate Pattern',
                                                               confirm_text='Convert All')
        return self.execute(context)

    def execute(self,context):
        global _ACTIVE_JOB
        if _ACTIVE_JOB: return {'CANCELLED'}
        o=context.object
        if not o or o.mode!='OBJECT': return {'CANCELLED'}
        try:
            original=o.get(SOURCE)
            if original and not hasattr(self,'job'):
                if original.name not in context.view_layer.objects: raise ValueError('The original is not in this view layer.')
                select(context,original)
                o.hide_set(True)
                original.hide_render=bool(o.get('swpb_source_was_render_hidden',False))
                o.hide_render=True
                return {'FINISHED'}
            if not hasattr(self,'job'):
                self.job=prepare(context,o)
                if len(self.job['poses'])>WARN_CUTS and not self.reviewed:
                    if not bpy.app.background and context.window:
                        return context.window_manager.invoke_props_dialog(self,width=434,title='Large Perforate Pattern',confirm_text='Convert All')
                    raise ValueError(f"{len(self.job['poses'])} cutters: interactive confirmation required.")
            self.steps=cut_steps(self.job)
            self.job['cut_seconds']=0.
            if bpy.app.background or not context.window:
                t=time.perf_counter()
                for _ in self.steps:pass
                self.job['cut_seconds']=time.perf_counter()-t
                return self.done(context)
            self.wm=context.window_manager
            self.area=context.area
            self.timer=self.wm.event_timer_add(.03,window=context.window)
            _ACTIVE_JOB=self
            self.done_count=0
            self.ready_mesh=False
            self.wm.progress_begin(0,len(self.job['poses'])+1)
            self.wm.modal_handler_add(self)
            self.progress()
            return {'RUNNING_MODAL'}
        except Exception as exc:
            self.cleanup()
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

    def progress(self):
        self.wm.progress_update(self.done_count)
        if self.area:
            label=f'Perforate: {self.done_count:,} / {len(self.job["poses"]):,}  •  Esc to cancel'
            if self.ready_mesh: label='Perforate: building the viewport preview  •  Esc to cancel before it starts'
            self.area.header_text_set(label)

    def cleanup(self):
        global _ACTIVE_JOB
        timer=getattr(self,'timer',None)
        self.timer=None
        if timer is not None:
            try:self.wm.event_timer_remove(timer)
            except (RuntimeError,ReferenceError):pass
            try:self.wm.progress_end()
            except (RuntimeError,ReferenceError):pass
            try:
                if self.area:self.area.header_text_set(None)
            except (RuntimeError,ReferenceError):pass
        if _ACTIVE_JOB is self: _ACTIVE_JOB=None
        self.steps=None
        self.job=None

    def cancel(self,context):
        self.cleanup()

    def done(self,context):
        r=finish(context,self.job)
        self.report({'INFO'},f"{r['swpb_count']:,} cutters | CAD {r['swpb_cut_seconds']:.1f}s | View {r['swpb_display_seconds']:.1f}s")
        self.cleanup()
        return {'FINISHED'}

    def modal(self,context,event):
        if event.type=='ESC':
            self.cleanup()
            self.report({'INFO'},'Conversion cancelled. Original and previous result kept.')
            return {'CANCELLED'}
        try:
            if event.type!='TIMER':
                return {'RUNNING_MODAL'}
            # Blender 5.3 Event does not expose an RNA timer member.
            # This extension permits one job at a time; generic TIMER ticks drive it.
            if self.ready_mesh: return self.done(context)
            t=time.perf_counter()
            try:
                while time.perf_counter()-t<.028:
                    self.done_count=next(self.steps)
            except StopIteration:
                self.ready_mesh=True
            self.job['cut_seconds']+=time.perf_counter()-t
            self.progress()
            return {'RUNNING_MODAL'}
        except Exception as exc:
            self.cleanup()
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class SWPB_OT_refine(bpy.types.Operator):
    bl_idname='swp_bridge.refine_display'
    bl_label='Refine Viewport'
    bl_description='Regenerate a clean shared-edge viewport mesh; does not redo cutting or change STEP'
    bl_options={'UNDO'}
    @classmethod
    def poll(cls,context):
        o=context.object
        return bool(o and o.mode=='OBJECT' and o.get(SOURCE) and o.get('nproto_brep') and not _ACTIVE_JOB)
    def execute(self,context):
        o=context.object;me=None
        try:
            if o.get('nproto_tex') or any(p.material_index for p in o.data.polygons):
                raise ValueError('This object has per-face materials; use NURBS Proto Re-tessellate to keep them.')
            st,_=runtime()
            mesher=import_module(st.__package__+'.brep_mesh')
            b=st.get_brep(o)
            import bmesh
            def valid(mesh,report):
                if not len(mesh.polygons) or report.problems:return False
                bm=bmesh.new()
                try:
                    bm.from_mesh(mesh)
                    return all(e.is_manifold for e in bm.edges)
                finally:bm.free()
            def build(trim):
                return mesher.mesh_from_brep(b,o.data.name+' - Refined View',light=True,detail='LOW',
                                             uv_mode='NONE',trim_quads=trim)
            me,report=build(False)
            if not valid(me,report):
                bpy.data.meshes.remove(me)
                me=None
                me,report=build(True)
                if not valid(me,report):
                    raise ValueError('Refinement could not make a closed display mesh. The previous view was kept.')
            old=o.data
            for material in old.materials:
                if material is not None: me.materials.append(material)
            o.data=me
            import_module(st.__package__+'.pivot').remember(o)
            o['swpb_fast_display']=False
            self.report({'INFO'},'Viewport mesh refined. CAD and STEP are unchanged.')
            return {'FINISHED'}
        except Exception as exc:
            if me and not me.users:bpy.data.meshes.remove(me)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class SWPB_PT_panel(bpy.types.Panel):
    bl_idname='SWPB_PT_panel'
    bl_label='Swbaek Perforate Bridge'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Perforate Bridge'
    def draw(self,context):
        o=context.object
        p=self.layout
        if o and o.get(SOURCE):
            p.operator('swp_bridge.convert',text='Back to Geometry Nodes',icon='LOOP_BACK')
            if o.get('swpb_fast_display',True):
                p.operator('swp_bridge.refine_display',icon='MOD_SMOOTH')
        elif find_modifier(o):
            p.operator('swp_bridge.convert',text='Convert to NURBS',icon='MOD_BOOLEAN')
        else:p.label(text='Select a Perforate 1.0.5 body',icon='INFO')

classes=(SWPB_OT_convert,SWPB_OT_refine,SWPB_PT_panel)
def register():
    for c in classes:bpy.utils.register_class(c)
def unregister():
    if _ACTIVE_JOB is not None: _ACTIVE_JOB.cleanup()
    for c in reversed(classes):bpy.utils.unregister_class(c)

