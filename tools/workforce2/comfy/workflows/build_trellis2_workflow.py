#!/usr/bin/env python3
"""Builds the pinned API-format workflow trellis2_image_to_mesh.api.json (+ .meta.json).
Derived from the official ComfyUI template '3d_pixal3d_trellis2_image_to_model' (Comfy-Org/workflow_templates,
TRELLIS.2 branch only: Pixal3D branch, texture baking and remeshing removed; Blender does mesh refinement).
Node ids are kept from the official template for traceability."""
import json, hashlib, os
here = os.path.dirname(os.path.abspath(__file__))
def N(cls, **inp): return {'class_type': cls, 'inputs': inp}
W = {
 '122': N('LoadImage', image='@image'),
 '193': N('LoadBackgroundRemovalModel', bg_removal_name='birefnet.safetensors'),
 '192': N('RemoveBackground', bg_removal_model=['193', 0], image=['122', 0], resolution=1024),
 '312': N('ImageCropToMask', images=['122', 0], masks=['192', 0], width=1024, height=1024, pad_factor=1.1, grow_mask=0, background='#000000'),
 '15':  N('CLIPVisionLoader', clip_name='dino_v3_L_naf_fp32.safetensors'),
 '299': N('Trellis2Conditioning', clip_vision_model=['15', 0], image=['312', 0]),
 '40':  N('UNETLoader', unet_name='trellis_2_int8_convrot.safetensors', weight_dtype='default'),
 '117': N('VAELoader', vae_name='trellis_2_shape_vae_bf16.safetensors'),
 '118': N('VAELoader', vae_name='trellis_2_texture_vae_bf16.safetensors'),
 # stage 1: sparse structure
 '199': N('CFGOverride', model=['40', 0], cfg=1, start_percent=0.667, end_percent=1),
 '125': N('RescaleCFG', model=['199', 0], multiplier=0.7),
 '108': N('ModelSamplingSD3', model=['125', 0], shift=5),
 '87':  N('EmptyTrellis2LatentStructure', batch_size=1),
 '3':   N('KSampler', model=['108', 0], seed='@seed', steps='@steps_structure', cfg=7.5, sampler_name='euler', scheduler='normal', positive=['299', 0], negative=['299', 1], latent_image=['87', 0], denoise=1),
 '119': N('VaeDecodeStructureTrellis2', samples=['3', 0], vae=['117', 0], resolution='32'),
 # stage 2: shape
 '279': N('CFGOverride', model=['40', 0], cfg=1, start_percent=0.769, end_percent=1),
 '126': N('RescaleCFG', model=['279', 0], multiplier=0.5),
 '91':  N('Trellis2ShapeStage', positive=['299', 0], negative=['299', 1], voxel=['119', 0]),
 '18':  N('KSampler', model=['126', 0], seed='@seed_shape', steps='@steps_shape', cfg=7.5, sampler_name='euler', scheduler='normal', positive=['91', 0], negative=['91', 1], latent_image=['91', 2], denoise=1),
 '94':  N('Trellis2UpsampleStage', positive=['91', 0], negative=['91', 1], shape_latent=['18', 0], vae=['117', 0], target_resolution='@target_resolution'),
 '23':  N('KSampler', model=['126', 0], seed='@seed_shape', steps=12, cfg=7.5, sampler_name='euler', scheduler='simple', positive=['94', 0], negative=['94', 1], latent_image=['94', 2], denoise=1),
 '92':  N('VaeDecodeShapeTrellis', samples=['23', 0], vae=['117', 0]),
 # stage 3: texture (vertex colours)
 '98':  N('Trellis2TextureStage', positive=['94', 0], negative=['94', 1], shape_latent=['23', 0]),
 '12':  N('KSampler', model=['126', 0], seed='@seed_texture', steps=12, cfg=1, sampler_name='euler', scheduler='normal', positive=['98', 0], negative=['98', 1], latent_image=['98', 2], denoise=1),
 '93':  N('VaeDecodeTextureTrellis', samples=['12', 0], vae=['118', 0], shape_subdivides=['92', 1]),
 # mesh clean-up with ComfyUI core nodes (official template path): remesh -> decimate -> smooth normals, then paint voxel colours
 '202': N('GetMeshInfo', mesh=['92', 0]),
 '241': N('RemeshMesh', **{'mesh': ['202', 0], 'resolution': '@remesh_resolution', 'sign_mode': 'solid', 'sign_mode.fill': 20.0, 'sign_mode.qef': False, 'band': 1.0, 'project_back': 0.0, 'fix_poles': False, 'smooth_iters': 20, 'drop_small_components': 0.01, 'precluster_max_verts': 20000000}),
 '186': N('DecimateMesh', mesh=['241', 0], target_face_count='@decimate_faces', placement_mode='midpoint'),
 '238': N('MeshSmoothNormals', mesh=['186', 0], crease_angle=180),
 '252': N('PaintMesh', mesh=['238', 0], voxel_colors=['93', 0]),
 '282': N('MeshToFile3D', mesh=['252', 0]),
 '322': N('SaveGLB', mesh=['282', 0], filename_prefix='@prefix'),
 '303': N('MaskPreview', mask=['192', 0]),
 '302': N('PreviewImage', images=['312', 0]),
}
slots = {
 'image': {'type': 'str', 'max_len': 128, 'where': [['122', 'image']]},
 'prefix': {'type': 'str', 'max_len': 96, 'where': [['322', 'filename_prefix']]},
 'seed': {'type': 'int', 'min': 0, 'max': 2**31 - 1, 'default': 56, 'where': [['3', 'seed']]},
 'seed_shape': {'type': 'int', 'min': 0, 'max': 2**31 - 1, 'default': 42, 'where': [['18', 'seed'], ['23', 'seed']]},
 'seed_texture': {'type': 'int', 'min': 0, 'max': 2**31 - 1, 'default': 43, 'where': [['12', 'seed']]},
 'steps_structure': {'type': 'int', 'min': 4, 'max': 24, 'default': 12, 'where': [['3', 'steps']]},
 'steps_shape': {'type': 'int', 'min': 4, 'max': 30, 'default': 20, 'where': [['18', 'steps']]},
 'remesh_resolution': {'type': 'int', 'min': 256, 'max': 1024, 'default': 768, 'where': [['241', 'resolution']]},
 'decimate_faces': {'type': 'int', 'min': 20000, 'max': 1000000, 'default': 200000, 'where': [['186', 'target_face_count']]},
 'target_resolution': {'type': 'int', 'min': 1024, 'max': 2048, 'default': 1024, 'choices': [1024, 1536, 2048], 'where': [['94', 'target_resolution']]},
}
path = os.path.join(here, 'trellis2_image_to_mesh.api.json')
json.dump(W, open(path, 'w'), indent=1)
meta = {
 'id': 'trellis2_image_to_mesh', 'version': 2, 'engine': 'comfyui',
 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(),
 'source': 'https://github.com/Comfy-Org/workflow_templates/blob/main/templates/3d_pixal3d_trellis2_image_to_model.json (TRELLIS.2 branch)',
 'models': ['trellis_2_int8_convrot.safetensors', 'trellis_2_shape_vae_bf16.safetensors', 'trellis_2_texture_vae_bf16.safetensors', 'dino_v3_L_naf_fp32.safetensors', 'birefnet.safetensors'],
 'output_node': '322', 'slots': slots,
 'min_vram_mb_estimate': 8000,
}
json.dump(meta, open(os.path.join(here, 'trellis2_image_to_mesh.meta.json'), 'w'), indent=1)
print('ok', meta['sha256'][:12])
