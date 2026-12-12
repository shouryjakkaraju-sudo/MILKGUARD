import bpy, os
HERE = r"C:\Users\shour\milkguard"
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "MILKGUARD_FILM.blend"))
sc = bpy.context.scene
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
sc.cycles.device = 'GPU'
sc.cycles.samples = 28
sc.render.resolution_x = 1800
sc.render.resolution_y = 760
sc.render.resolution_percentage = 100
sc.render.image_settings.media_type = 'IMAGE'
sc.render.image_settings.file_format = 'PNG'
sc.frame_set(235)
sc.camera = bpy.data.objects["CAM_Cine_Hero"]
sc.render.filepath = os.path.join(HERE, "renders", "cinematic_poster.png")
bpy.ops.render.render(write_still=True)
print("POSTER DONE")
