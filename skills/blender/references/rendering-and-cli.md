# Rendering and CLI

Command-line rendering, engine and device setup, output formats, color management, cameras and lights.

## Command line

```bash
blender -b scene.blend -o /tmp/out/frame_#### -F PNG -x 1 -f 1
blender -b scene.blend -o /tmp/out/frame_#### -s 1 -e 120 -a
blender -b scene.blend -f 1..10,20 -f +1
blender -b scene.blend -E CYCLES -f 1 -- --cycles-device METAL+CPU
```

- Arguments run left to right, and `-f`/`-a` render when they are reached. Put the `.blend` first and every setting (`-o`, `-F`, `-E`, `-s`, `-e`, `--python`) before `-f` or `-a`; settings after it apply to nothing.
- `-o` sets the output path: `#` characters become the zero-padded frame number, `//` is relative to the `.blend`, and `-x 1` appends the file extension. Without `#`, Blender appends four digits.
- `-f` takes a list: `-f 1,5,10`, ranges `-f 1..10`, and frames relative to the scene range `-f +1` or `-f -1`. `-j` sets the frame step and `-t` the thread count (`0` for all cores).
- `-E` takes `CYCLES`, `BLENDER_EEVEE` or `BLENDER_WORKBENCH`; `-E help` lists what is installed.
- `--cycles-device` goes after `--` and takes `CPU`, `CUDA`, `OPTIX`, `HIP`, `ONEAPI` or `METAL`; append `+CPU` to render on the CPU as well.
- EEVEE and Workbench render through the GPU even with `-b`. On a server without a GPU driver, render with Cycles on the CPU.
- Override scene settings for a CLI render with a short `--python-expr` placed before `-f`, as in `--python-expr "import bpy; bpy.context.scene.cycles.samples = 64"`.

## Engines and devices

`scene.render.engine` is `CYCLES`, `BLENDER_EEVEE` or `BLENDER_WORKBENCH`. To render Cycles on the GPU set both the scene device and the preferences, then confirm a device is enabled:

```python
import bpy

scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences

def enable_gpu():
    for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == backend]
        if gpus:
            for device in prefs.devices:
                device.use = device.type == backend
            return backend
    return None

backend = enable_gpu()
scene.cycles.device = "GPU" if backend else "CPU"
print(backend, [(d.name, d.type, d.use) for d in prefs.devices])
```

- `compute_device_type` accepts only the backends compiled for the platform; others raise `TypeError`. On macOS that is `METAL`.
- With `--factory-startup` the run starts from default preferences, so the script enables devices on every run.
- `scene.cycles`: `samples`, `use_adaptive_sampling`, `adaptive_threshold`, `time_limit`, `use_denoising`, `denoiser` (`OPENIMAGEDENOISE`, or `OPTIX` where an NVIDIA GPU is present), `denoising_use_gpu`, `max_bounces`, `seed`, `use_animated_seed`. Use `use_animated_seed = True` for animations so noise does not stay fixed across frames.
- `scene.eevee`: `taa_render_samples`, `use_raytracing`, `ray_tracing_method`, `use_shadows`, `shadow_ray_count`, `shadow_step_count`, `use_fast_gi`, `fast_gi_method`, `motion_blur_steps` (motion blur itself is `scene.render.use_motion_blur`). Ambient occlusion distance lives on the view layer: `view_layer.eevee.ambient_occlusion_distance`.
- `scene.render.use_persistent_data = True` keeps Cycles render data in memory between frames, so an animation render skips re-syncing unchanged scene data.

## Output

`image_settings.media_type` (`IMAGE`, `MULTI_LAYER_IMAGE`, `VIDEO`) decides which `file_format` values are valid; set it first.

```python
import bpy

scene = bpy.context.scene
render = scene.render
render.resolution_x = 64
render.resolution_y = 64
render.resolution_percentage = 100
render.film_transparent = True
settings = render.image_settings
settings.media_type = "IMAGE"
settings.file_format = "PNG"
settings.color_mode = "RGBA"
settings.color_depth = "16"
render.filepath = "/tmp/out/still.png"
scene.eevee.taa_render_samples = 4
bpy.ops.render.render(write_still=True)

check = bpy.data.images.load(render.filepath)
print(check.size[:], check.pixels[3])
```

- `bpy.ops.render.render(write_still=True)` writes one frame to `render.filepath`; `animation=True` writes the frame range using `#` in the path. The `Render Result` image has no pixel data in background mode, so read the written file to check a render.
- `render.frame_path(frame=n)` returns the exact path a frame will be written to.
- `IMAGE` formats: `PNG`, `JPEG`, `WEBP`, `AVIF`, `OPEN_EXR`, `TIFF`, `TARGA`, `BMP`, `HDR`, `JPEG2000`, `DPX`, `CINEON`. `MULTI_LAYER_IMAGE` is `OPEN_EXR_MULTILAYER` (all passes in one file). `color_mode` is `BW`, `RGB` or `RGBA`; `color_depth` depends on the format (`8`/`16` for PNG, `16`/`32` for EXR).
- EXR compression is `settings.exr_codec`: `ZIP` (lossless, default choice), `PIZ` (lossless, grainy images), `DWAA`/`DWAB` (lossy, small).
- For distributed or restartable animation renders set `render.use_overwrite = False` and `render.use_placeholder = True`, so each process skips frames another has started.

Video:

```python
import bpy

scene = bpy.context.scene
scene.render.image_settings.media_type = "VIDEO"
ffmpeg = scene.render.ffmpeg
ffmpeg.format = "MPEG4"
ffmpeg.codec = "H264"
ffmpeg.constant_rate_factor = "HIGH"
ffmpeg.ffmpeg_preset = "GOOD"
ffmpeg.audio_codec = "AAC"
scene.render.filepath = "/tmp/out/preview.mp4"
print(scene.render.image_settings.file_format, ffmpeg.format, ffmpeg.codec)
```

`ffmpeg.format` is the container (`MPEG4`, `MKV`, `WEBM`, `QUICKTIME`, ...) and `ffmpeg.codec` the video codec (`H264`, `H265`, `AV1`, `PRORES`, `FFV1`, ...). A crashed video render loses the file, so for long renders write an image sequence and encode it afterwards.

## Color management

- `scene.view_settings.view_transform` defaults to `AgX`. Use `Standard` when the render must reproduce exact input colors (UI art, sprites, texture bakes through the camera, comparisons with reference images); use `Khronos PBR Neutral` for product renders that should keep base colors close to sRGB values.
- `view_settings.look` takes names prefixed by the view, such as `AgX - Punchy` and `AgX - High Contrast`; `None` for no look.
- `view_settings.exposure` and `gamma` adjust the view; `display_settings.display_device` is `sRGB` by default.
- Images written as PNG, JPEG or video have the view transform applied. EXR stores scene-linear values without it.

## Cameras and lights

```python
import math

import bpy
from mathutils import Vector

scene = bpy.context.scene
target = bpy.data.objects.new("Target", None)
scene.collection.objects.link(target)

cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 50
cam = bpy.data.objects.new("Camera", cam_data)
cam.location = (6, -6, 4)
scene.collection.objects.link(cam)
track = cam.constraints.new("TRACK_TO")
track.target = target
scene.camera = cam

key_data = bpy.data.lights.new("Key", "AREA")
key_data.energy = 500
key_data.size = 2
key = bpy.data.objects.new("Key", key_data)
key.location = (4, -2, 5)
key.rotation_euler = (Vector((0, 0, 0)) - key.location).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(key)

sun_data = bpy.data.lights.new("Sun", "SUN")
sun_data.energy = 3
sun_data.angle = math.radians(1)
sun = bpy.data.objects.new("Sun", sun_data)
scene.collection.objects.link(sun)
print(scene.camera.name, [o.type for o in scene.objects])
```

- Without `scene.camera` the render operator raises `RuntimeError: Cannot render, no camera`.
- Cameras and lights look down their local `-Z` axis; `to_track_quat("-Z", "Y")` aims one at a point without a constraint. A Track To constraint defaults to `TRACK_NEGATIVE_Z` with `UP_Y`, which suits both.
- Light `energy` is in watts for point, spot and area lights and in W/m² (irradiance) for sun lights, so a sun needs values around 1 to 10 and an area light hundreds.
