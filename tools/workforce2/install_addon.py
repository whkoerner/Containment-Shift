# Runs INSIDE Blender (background) against the isolated profile. Installs the official MCP add-on.
import bpy, os, addon_utils
zip_path = os.environ['BMCP_ADDON_ZIP']
print('BLENDER_VERSION', bpy.app.version_string)
print('USER_RESOURCES', os.environ.get('BLENDER_USER_RESOURCES'))
print('REPOS', [r.module for r in bpy.context.preferences.extensions.repos])
res = bpy.ops.extensions.package_install_files(filepath=zip_path, repo='user_default', enable_on_install=True)
print('INSTALL_RESULT', res)
mod = 'bl_ext.user_default.mcp'
print('ADDON_ENABLED', addon_utils.check(mod))
try:
    p = bpy.context.preferences.addons[mod].preferences
    p.host = '127.0.0.1'; p.port = 9876; p.use_autostart = False
    print('PREFS_SET host=%s port=%s autostart=%s' % (p.host, p.port, p.use_autostart))
except Exception as e:
    print('PREFS_ERROR', repr(e))
bpy.ops.wm.save_userpref()
print('DONE')
